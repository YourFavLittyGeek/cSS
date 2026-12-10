"""grade_split.py - one-time development / lockbox split of the radiologist's per-hemisphere graded cases (HANDOVER_UNIVERSAL_BRAIN_WORK
step B; IDEAS_FROM_UNIVERSAL_BRAIN 10.1 / 10.2). Additive and INERT until the owner seals a split.

Why: about 500 patients have radiologist L / R cSS grades (0-2). They are a second, larger label source. Before ANY code learns from or is
judged on them, they are split once, so that a sealed part stays untouched for one final evaluation.

Rule (written before the split; owner decisions 2026-12-09: MRN ids, 25 % lockbox, seal now + import guard):
  * one row per sheet line: MRN (the sheet's "ID" / "Patient ID" column), R, L (0-2); names and every other column are dropped on reading;
    a line without both grades is counted as ungraded and left out;
  * a patient = one MRN (several lines = several exams: all kept; stratum = the highest L + R of the patient's lines, 0-4);
  * a patient of the existing sealed lockbox (lockbox.is_lockbox of a matched project record) goes to the grade LOCKBOX, never development;
  * any other patient who already has a project record (the identity vault knows the MRN) is DEVELOPMENT - the project patients were all
    used for development, a lockbox patient must never have been trained on;
  * the other patients: per stratum, ordered by sha256(RULE_SALT + salted MRN key), the first round(fraction x n) go to the LOCKBOX;
  * the MRN is never written: only "mrn:" + sha256(lockbox salt | grade-mrn | canonical MRN). Project patients are keyed by their registry
    patient uuid (no identifiers).
Storage (<CSS_BASE>/percival/):
  lockbox/grade_split.json      schema, rule, fraction, counts per stratum, lockbox keys, sheet + plan sha256, sealed_at / by / reason
  lockbox/grades_lockbox.json   the lockbox patients' grades (salted keys) - read only through lockbox_grades() after authorisation
  lockbox/grade_blocked.json    salted patient hashes of lockbox patients imported later (import guard) - lockbox.py refuses them
  grades/dev_grades.json        the development grades {registry patient uuid | salted MRN key: [{L, R, total}]}
  grades/links.json             {salted MRN key: registry patient uuid} for development patients imported after the split
Events go to the lockbox events log (lockbox/events.jsonl): grade_split_sealed, grade_lockbox_import, grade_evaluation_authorized / refused.
"""
import hashlib
import json
import os
import re
import sys
import time

from . import lockbox as LB

SCHEMA = "percival-grade-split/1.0"
CONFIRM = "SEAL GRADE SPLIT"
EVAL_CONFIRM = "OPEN GRADE LOCKBOX ONCE"
RULE_SALT = "percival-grade-split-v1"
RULE = ("lockbox = every patient of the existing sealed lockbox + per stratum (highest L + R of the patient, 0-4) the first round(fraction x n) "
        "of the patients not in the project, ordered by sha256(rule salt + salted MRN key); development = the other patients already in the "
        "project (vault MRN match) + the rest not drawn")


# ------------------------------------------------------------------ paths
def _p(base, *parts): return os.path.join(LB._base(base), "percival", *parts)
def split_path(base=None): return _p(base, "lockbox", "grade_split.json")
def lockbox_grades_path(base=None): return _p(base, "lockbox", "grades_lockbox.json")
def blocked_path(base=None): return _p(base, "lockbox", "grade_blocked.json")
def dev_path(base=None): return _p(base, "grades", "dev_grades.json")
def links_path(base=None): return _p(base, "grades", "links.json")


def _read(p, d=None):
    try:
        with open(p) as f: return json.load(f)
    except (OSError, ValueError): return d


def _write_new(p, obj):
    """create, never overwrite (O_EXCL)"""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as f: json.dump(obj, f, indent=1, sort_keys=True)


def _write_replace(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f: json.dump(obj, f, indent=1, sort_keys=True)
    os.replace(p + ".tmp", p)


# ------------------------------------------------------------------ MRN keys
def canon_mrn(x):
    """the one MRN form used for hashing: text, '1234.0' (Excel number) -> '1234', no spaces, upper case, leading zeros of an all-digit id
    removed (Excel drops them). '' when empty."""
    s = re.sub(r"\s+", "", str(x if x is not None else "")).upper()
    if s in ("", "NAN", "NONE"): return ""
    if re.fullmatch(r"\d+\.0+", s): s = s.split(".")[0]
    if s.isdigit(): s = s.lstrip("0") or "0"
    return s


def mrn_key(salt, mrn):
    c = canon_mrn(mrn)
    return ("mrn:" + hashlib.sha256(f"{salt}|grade-mrn|{c}".encode()).hexdigest()[:32]) if c and salt else ""


def _order(key): return hashlib.sha256((RULE_SALT + key).encode()).hexdigest()


# ------------------------------------------------------------------ the sheet
GRADE_ALIASES = {**dict.fromkeys(["rsuperficialsiderosis", "rightsuperficialsiderosis", "rsiderosis"], "expert_R"),
                 **dict.fromkeys(["lsuperficialsiderosis", "leftsuperficialsiderosis", "lsiderosis"], "expert_L"),
                 "mrn": "patient_id"}
HEADER_SCAN = 10                                                                # header row searched in the first 10 lines of each tab


def _tables(path):
    """every (tab name, raw frame without header) of the file: all tabs of a workbook, the one table of a csv"""
    import pandas as pd
    if str(path).lower().endswith((".xlsx", ".xls", ".xlsm")):
        return list(pd.read_excel(path, sheet_name=None, header=None, dtype=str).items())
    return [("csv", pd.read_csv(path, header=None, dtype=str))]


def read_sheet(path):
    """the radiologist's sheet (.xlsx / .csv) -> (entries [dict(mrn, L, R, total)], counts). Column names as compare_grades.py reads them
    ('ID' / 'Patient ID' / 'MRN' -> MRN, 'R css', 'L css') plus 'R/L superficial siderosis'. The header row may be any of the first 10
    lines; of a workbook the tab with the most graded lines is used (its name is in the counts). Names and every other column are dropped."""
    here = os.path.dirname(os.path.abspath(__file__))
    scripts = os.path.abspath(os.path.join(here, "..", "..", "..", "scripts"))
    if scripts not in sys.path: sys.path.insert(0, scripts)
    from compare_grades import ALIASES
    al = dict(ALIASES, **GRADE_ALIASES)
    best = None
    for tab, raw in _tables(path):
        for h in range(min(HEADER_SCAN, len(raw))):
            names = [al.get(re.sub(r"[^a-z0-9]", "", str(c).lower()), None) if isinstance(c, str) else None for c in raw.iloc[h]]
            if not {"patient_id", "expert_L", "expert_R"} <= set(names): continue
            col = {n: names.index(n) for n in ("patient_id", "expert_L", "expert_R")}   # first column of each name
            body = raw.iloc[h + 1:].dropna(how="all")
            out, n_ung, n_noid, n_bad = [], 0, 0, 0
            for mrn, L, R in zip(body.iloc[:, col["patient_id"]], body.iloc[:, col["expert_L"]], body.iloc[:, col["expert_R"]]):
                if not canon_mrn(mrn): n_noid += 1; continue
                try: L, R = int(float(L)), int(float(R))
                except (TypeError, ValueError): n_ung += 1; continue
                if L not in (0, 1, 2) or R not in (0, 1, 2): n_bad += 1; continue
                out.append(dict(mrn=str(mrn), L=L, R=R, total=L + R))
            rc = dict(tab=str(tab), header_line=h + 1, lines=int(len(body)), graded_lines=len(out), ungraded_lines=n_ung,
                      lines_without_id=n_noid, lines_out_of_range=n_bad)
            if best is None or len(out) > len(best[0]): best = (out, rc)
            break
    if best is None:
        raise ValueError("sheet: no tab with the columns MRN (or 'ID' / 'Patient ID'), 'R css' and 'L css' "
                         "(or 'R/L superficial siderosis') in its first 10 lines")
    return best


# ------------------------------------------------------------------ the split (pure: no file written)
def plan_split(entries, salt, fraction, resolve, in_lockbox=None):
    """entries: read_sheet rows. resolve(mrn) -> list of registry patient uuids with that MRN ([] = not in the project); None = cannot tell
    (vault locked) -> refused. in_lockbox(patient uuid) -> True for a patient of the existing sealed lockbox: such a patient goes to the
    grade LOCKBOX (salted MRN key), never to development. -> dict(development={key: [grades]}, lockbox={key: [grades]}, counts) -
    deterministic, order-independent."""
    in_lockbox = in_lockbox or (lambda u: False)
    if not (0 < float(fraction) < 1): raise ValueError("fraction must be between 0 and 1")
    if not salt: raise ValueError("no lockbox salt")
    pats = {}
    for e in entries:
        k = mrn_key(salt, e["mrn"])
        q = pats.setdefault(k, dict(mrn=e["mrn"], grades=[]))
        q["grades"].append(dict(L=e["L"], R=e["R"], total=e["total"]))
    dev, lock, strata, n_proj, n_multi_rec, n_sealed = {}, {}, {}, 0, 0, 0
    for k, q in pats.items():
        hit = resolve(q["mrn"])
        if hit is None: raise LB.LockboxViolation("the identity vault must be unlocked to match the sheet's MRNs to project patients")
        g = sorted(q["grades"], key=lambda x: (x["L"], x["R"]))
        if hit and any(in_lockbox(u) for u in set(hit)):                       # existing sealed lockbox patient -> grade lockbox
            n_sealed += 1; lock[k] = dict(grades=g, registry=True)
        elif hit:
            n_proj += 1; n_multi_rec += int(len(set(hit)) > 1)
            dev[sorted(set(hit))[0]] = dict(grades=g, registry=True)
        else:
            strata.setdefault(max(x["total"] for x in g), []).append((k, g))
    per = {}
    for s in sorted(strata):
        lst = sorted(strata[s], key=lambda kg: _order(kg[0])); n_l = int(float(fraction) * len(lst) + 0.5)
        for i, (k, g) in enumerate(lst):
            (lock if i < n_l else dev)[k] = dict(grades=g, registry=False)
        per[str(s)] = dict(new_patients=len(lst), lockbox=n_l, development=len(lst) - n_l)
    return dict(development=dev, lockbox=lock, counts=dict(patients=len(pats), project_patients_development=n_proj, sealed_lockbox_patients=n_sealed,
                                                           project_patients_with_several_records=n_multi_rec, new_patients=sum(len(v) for v in strata.values()),
                                                           lockbox_patients=len(lock), development_patients=len(dev), per_stratum=per))


def _digest(P):
    return hashlib.sha256(json.dumps(dict(d=sorted(P["development"]), l=sorted(P["lockbox"]), c=P["counts"]), sort_keys=True).encode()).hexdigest()


def dry_run(sheet, fraction, resolve, base=None):
    """what a seal would do - counts only, nothing written (a salt is read, never created: without one the keys are drawn with a temporary
    salt and the digest is marked provisional)"""
    if sealed_split(base): raise LB.LockboxViolation("the graded cases were already split - the split is made once")
    E, rc = read_sheet(sheet); salt = LB._salt(base)
    P = plan_split(E, salt or "dry-run-provisional", fraction, resolve, in_lockbox=lambda u: LB.is_lockbox(u, base))
    return dict(counts=P["counts"], reading=rc, fraction=float(fraction), rule=RULE, phrase=CONFIRM, digest=_digest(P) if salt else None,
                provisional=not salt, sheet_sha256=LB.file_sha256(sheet))


def seal_split(sheet, fraction, by, reason, confirm, plan_path, resolve, base=None):
    """the real, one-time split. Refuses: wrong phrase, automated / unnamed actor, no reason, no plan file, an existing split."""
    if confirm != CONFIRM: raise LB.LockboxViolation(f"type exactly '{CONFIRM}'")
    if str(by or "").strip().lower() in LB.AUTOMATED or not str(reason or "").strip():
        raise LB.LockboxViolation("a named person and a reason are required")
    if not plan_path or not os.path.isfile(plan_path):
        raise LB.LockboxViolation("a pre-registered evaluation plan file is required (its sha256 is sealed with the split)")
    if sealed_split(base) or os.path.exists(lockbox_grades_path(base)) or os.path.exists(dev_path(base)):
        raise LB.LockboxViolation("the graded cases were already split - the split is made once")
    E, rc = read_sheet(sheet); salt = LB._salt(base, create=True)
    P = plan_split(E, salt, fraction, resolve, in_lockbox=lambda u: LB.is_lockbox(u, base))
    rec = dict(schema=SCHEMA, rule=RULE, rule_salt=RULE_SALT, fraction=float(fraction), counts=P["counts"], reading=rc,
               lockbox_keys=sorted(P["lockbox"]), sheet_sha256=LB.file_sha256(sheet), plan_sha256=LB.file_sha256(plan_path),
               plan_file=os.path.basename(plan_path), sealed_at=time.strftime("%Y-%m-%d %H:%M:%S"), sealed_by=str(by).strip(),
               reason=str(reason).strip(), digest=_digest(P))
    _write_new(lockbox_grades_path(base), {k: v["grades"] for k, v in P["lockbox"].items()})
    _write_new(dev_path(base), dict(schema=SCHEMA, patients=P["development"]))
    _write_new(split_path(base), rec)                                          # last: its presence = sealed
    LB._event(base, "grade_split_sealed", n_lockbox=len(P["lockbox"]), n_development=len(P["development"]), by=rec["sealed_by"],
              plan_sha256=rec["plan_sha256"], sheet_sha256=rec["sheet_sha256"])
    return rec


def sealed_split(base=None):
    return _read(split_path(base)) if LB._dir(base) else None


# ------------------------------------------------------------------ reading
def dev_grades(base=None):
    """{registry patient uuid | salted MRN key: [{L, R, total}]} for the DEVELOPMENT patients only. Development patients imported after the
    split are re-keyed to their registry patient uuid (links.json). Any patient of a sealed lockbox (main or grade) is left out."""
    S = sealed_split(base)
    if not S: raise LB.LockboxViolation("the graded cases have not been split yet - no grade may be read before the split")
    D = (_read(dev_path(base), {}) or {}).get("patients") or {}
    lk = set(S.get("lockbox_keys") or [])
    links = _read(links_path(base), {}) or {}
    out = {}
    for k, v in D.items():
        if k in lk: raise LB.LockboxViolation("a lockbox key is in the development grades - refused")
        kk = links.get(k, k)
        if not kk.startswith("mrn:") and LB.is_lockbox(kk, base): continue
        out[kk] = v["grades"]
    return out


def authorize_grade_evaluation(model_hash, grade_head_version, plan_path, by, reason, confirm, base=None):
    """one-time authorisation to read the lockbox grades for the sealed plan (as lockbox.authorize_evaluation). The exact frozen model hash AND
    the grade-head version (e.g. 'score_css-top30' for the baseline, or the step C head's version id) are named here and recorded."""
    S = sealed_split(base)
    def refuse(why):
        LB._event(base, "grade_evaluation_refused", why=why, model_hash=model_hash, by=by)
        raise LB.LockboxViolation(why)
    if not S: refuse("the graded cases have not been split")
    if confirm != EVAL_CONFIRM: refuse(f"type exactly '{EVAL_CONFIRM}'")
    if str(by or "").strip().lower() in LB.AUTOMATED or not str(reason or "").strip(): refuse("a named person and a reason are required")
    if not model_hash or len(str(model_hash)) < 12: refuse("a frozen model hash is required")
    if not str(grade_head_version or "").strip(): refuse("the grade-head version is required")
    if not plan_path or not os.path.isfile(plan_path) or LB.file_sha256(plan_path) != S["plan_sha256"]:
        refuse("the evaluation plan does not match the sealed plan (sha256)")
    if any(e.get("kind") == "grade_evaluation_authorized" and e.get("plan_sha256") == S["plan_sha256"] for e in LB.events(base)):
        refuse("the grade lockbox was already opened for this plan - it is spent")
    rec = dict(plan_sha256=S["plan_sha256"], model_hash=str(model_hash), grade_head_version=str(grade_head_version).strip(), by=str(by).strip(), reason=str(reason).strip(), n_patients=len(S["lockbox_keys"]))
    LB._event(base, "grade_evaluation_authorized", **rec)
    return rec


def lockbox_grades(model_hash, grade_head_version, base=None):
    """the lockbox grades - ONLY after authorize_grade_evaluation for this frozen model hash and grade-head version"""
    S = sealed_split(base)
    if not S: raise LB.LockboxViolation("the graded cases have not been split")
    ok = any(e.get("kind") == "grade_evaluation_authorized" and e.get("plan_sha256") == S["plan_sha256"] and e.get("model_hash") == str(model_hash)
             and e.get("grade_head_version") == str(grade_head_version or "").strip() for e in LB.events(base))
    if not ok:
        LB._event(base, "grade_lockbox_read_refused", model_hash=model_hash)
        raise LB.LockboxViolation("lockbox grades are read only through the one authorised evaluation (authorize_grade_evaluation)")
    return _read(lockbox_grades_path(base), {})


# ------------------------------------------------------------------ import guard
def check_mrn(mrn, base=None):
    """-> 'lockbox' | 'development' | None (not graded / no split). Fails closed: a sealed split without its salt -> LockboxViolation."""
    S = sealed_split(base)
    if not S: return None
    salt = LB._salt(base)
    if not salt: raise LB.LockboxViolation("grade split sealed without its salt")
    k = mrn_key(salt, mrn)
    if not k: return None
    if k in set(S.get("lockbox_keys") or []): return "lockbox"
    if k in ((_read(dev_path(base), {}) or {}).get("patients") or {}): return "development"
    return None


def on_import(mrn, patient_uuid, base=None):
    """after an import commit: a grade-LOCKBOX patient is recorded as blocked (salted patient hash; lockbox.py then refuses the patient in
    every training / gather / view path); a graded DEVELOPMENT patient is linked to its registry patient uuid. No MRN is written."""
    st = check_mrn(mrn, base)
    if not st or not patient_uuid: return st
    salt = LB._salt(base)
    if st == "lockbox":
        B = _read(blocked_path(base), {}) or {}; H = set(B.get("patient_hashes") or [])
        h = LB._ph(salt, str(patient_uuid))
        if h not in H:
            H.add(h); _write_replace(blocked_path(base), dict(schema=SCHEMA, patient_hashes=sorted(H)))
            LB._event(base, "grade_lockbox_import", n_patients=len(H))
    else:
        L = _read(links_path(base), {}) or {}; k = mrn_key(salt, mrn)
        if L.get(k) != str(patient_uuid): L[k] = str(patient_uuid); _write_replace(links_path(base), L)
    return st


def blocked_patient_hashes(base=None):
    return set((_read(blocked_path(base), {}) or {}).get("patient_hashes") or [])


def state(base=None):
    """for the app: sealed or not + counts (no keys, no identifiers)"""
    S = sealed_split(base)
    if not S: return dict(sealed=False)
    return dict(sealed=True, sealed_at=S["sealed_at"], fraction=S["fraction"], counts=S["counts"], imported_lockbox_patients=len(blocked_patient_hashes(base)),
                linked_development_patients=len(_read(links_path(base), {}) or {}))
