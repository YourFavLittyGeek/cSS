"""lockbox_seal.py - P2.2 item 7 (2026-12-08): seal the lockbox AFTER the import and the patient de-duplication and BEFORE detection.

Owner decisions: development patients = every patient of the existing 117 exams; the lockbox reference is the owner's blind free read of
the lockbox exams (no ALBUS, no scores).

  selection   the non-development patients of the identity registry, ordered by sha256("percival-lockbox-v1|" + patient uuid); the first
              n form the lockbox. Seed, rule and counts are recorded in sealed.json. P2.3 item 1: the app always sends n (blank / invalid
              is refused there); n=None (= all of them) remains only for the command line and the library.
  eligibility P2.3 item 2 (owner correction 2026-12-09): the lockbox may only be drawn from patients that were NEVER processed, labelled or
              used in any experiment. touched_codes() lists every such exam from explicit sources (TOUCH_SOURCES); every patient with a
              touched exam is development and is left out of the pool (counted by reason, codes never reported), and the seal itself
              refuses a touched patient again (assert_untouched + lockbox.seal's development clash check).
  all exams   every exam of a lockbox patient is in the lockbox (salted exam hashes in sealed.json -> lockbox.is_lockbox_study);
  analysis    each lockbox patient's EARLIEST exam (study date from its DICOM header) is the analysis exam (salted hash recorded).
  refuses     open duplicate-patient conflicts, exams without a verified / declared patient link, a lockbox exam that already has
              detector output, or anything lockbox.seal refuses (no plan file, unnamed actor, no reason, wrong phrase, existing seal).

Reads the identity REGISTRY only (uuids and codes); the vault is never opened. Nothing is written except percival/lockbox/.
usage (the owner): python -m uengine.percival.lockbox_seal --base <project> --plan <plan file> --by <name> --reason <text>
                   --confirm "SEAL LOCKBOX" --development-codes <file with the 117 study codes> [--n N]
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

from . import lockbox as LB

SEED = "percival-lockbox-v1"
RULE = "non-development patients ordered by sha256(seed|patient_uuid); the first n"


class SealRefused(PermissionError):
    pass


# ------------------------------------------------------------------ P2.3 item 2: lockbox eligibility (never-touched patients only)
AUDIT_USED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_used_codes.txt")   # tools/make_audit_used_codes.py
TOUCH_SOURCES = (
    ("processed", "detector output: review/<code>_candidates.csv / _candidates.nii.gz / _excluded.csv"),
    ("calls", "any call: review/<code>_calls.csv, _calls_<reviewer>.csv (the call ledger's sources), _events_*.jsonl, _final*.json, "
              "_review_log.csv, review/call_history/<code>/, historical/<code>/ (earlier-version reviews)"),
    ("missed", "any missed-cSS mark: review/<code>_missed.csv, _missed_*.csv"),
    ("free_read", "any free-read record: percival/reference_standard/records.jsonl (field study) and drafts/*/<code>[.submitted].json"),
    ("audit", "any appearance in a committed audit result (audit_used_codes.txt, generated from audit/**/*.json)"),
)
_REVIEW_RX = re.compile(r"^(.+?)_(candidates\.csv|candidates\.nii\.gz|excluded\.csv|calls(?:_.+)?\.csv|events_.+\.jsonl|final(?:_.+)?\.json"
                        r"|review_log\.csv|missed(?:_.+)?\.csv)$")


def _review_reason(suffix):
    if suffix.startswith(("candidates", "excluded")): return "processed"
    if suffix.startswith("missed"): return "missed"
    return "calls"


def audit_used_codes(path=None):
    """study codes listed in the committed audit list file (comments and blank lines ignored). A missing file -> SealRefused (fail closed:
    without the list nobody can say which exams were used in an experiment)."""
    p = path or AUDIT_USED_FILE
    if not os.path.isfile(p): raise SealRefused(f"audit list missing ({os.path.basename(p)}) - cannot check lockbox eligibility")
    with open(p) as f:
        return frozenset(x.strip() for x in f if x.strip() and not x.lstrip().startswith("#"))


def touched_codes(base, audit_path=None):
    """-> {study code: set of reasons} for every exam that was processed, called, marked, free-read or used in an audit result (TOUCH_SOURCES).
    Reads file NAMES under review/, review/call_history/, historical/ and the free-read drafts, plus the 'study' field of the free-read
    records; never a patient file's content. Unreadable sources raise (fail closed)."""
    out = {}
    add = lambda c, why: out.setdefault(str(c), set()).add(why)
    rd = os.path.join(base, "review")
    if os.path.isdir(rd):
        for f in os.listdir(rd):
            m = _REVIEW_RX.match(f)
            if m: add(m.group(1), _review_reason(m.group(2)))
        ch = os.path.join(rd, "call_history")
        if os.path.isdir(ch):
            for c in os.listdir(ch):
                if os.path.isdir(os.path.join(ch, c)) and os.listdir(os.path.join(ch, c)): add(c, "calls")
    hd = os.path.join(base, "historical")
    if os.path.isdir(hd):
        for c in os.listdir(hd):
            if os.path.isdir(os.path.join(hd, c)) and os.listdir(os.path.join(hd, c)): add(c, "calls")
    rs = os.path.join(base, "percival", "reference_standard")
    rec = os.path.join(rs, "records.jsonl")
    if os.path.exists(rec):
        with open(rec) as f:
            for x in f:
                if x.strip():
                    st = json.loads(x).get("study")
                    if st: add(st, "free_read")
    for f in glob.glob(os.path.join(rs, "drafts", "*", "*.json")):
        n = os.path.basename(f); add(n[:-len(".submitted.json")] if n.endswith(".submitted.json") else n[:-5], "free_read")
    for c in audit_used_codes(audit_path): add(c, "audit")
    return out


def _study_names(st):
    return {str(x) for x in (st.get("file_key"), st.get("deid_code")) if x}


def assert_untouched(base, patients, registry=None, touched=None):
    """the seal's own guard: refuses when any exam of any given patient is touched. Counts by reason only (no code, no patient)."""
    R = registry or _registry(base); T = touched_codes(base) if touched is None else touched; P_ = {str(p) for p in patients}
    hit_p, why = set(), {}
    for st in R.get("studies", {}).values():
        if st.get("retired") or str(st.get("patient_uuid")) not in P_: continue
        rs = set().union(*[T.get(n, set()) for n in _study_names(st)])
        if rs:
            hit_p.add(str(st["patient_uuid"]))
            for r in rs: why[r] = why.get(r, 0) + 1
    if hit_p:
        raise SealRefused(f"not sealed: {len(hit_p)} patient(s) were already processed, labelled or used in an experiment (exams by reason: "
                          + ", ".join(f"{k} {v}" for k, v in sorted(why.items())) + ") - the lockbox may only hold never-touched patients")
    return True


def _registry(base):
    with open(os.path.join(base, "app_data", "identity", "registry.json")) as f:
        return json.load(f)


def _linked(st):
    return bool((st.get("identity_confirmed") or {}).get("at")) or str(st.get("identity_basis", "")).startswith("import:")


def dicom_study_date(base, code):
    """YYYYMMDD from the first readable DICOM header under raw/<code>/ (pixels not read), or '' (no date never wins 'earliest')"""
    try:
        import pydicom
    except ImportError:
        return ""
    for p in sorted(glob.glob(os.path.join(base, "raw", code, "**", "*"), recursive=True)):
        if os.path.isfile(p):
            try:
                d = pydicom.dcmread(p, stop_before_pixels=True, force=True)
                v = str(getattr(d, "StudyDate", "") or "")
                if len(v) == 8 and v.isdigit():
                    return v
            except Exception:
                continue
    return ""


def plan_selection(base, development_codes, n=None, registry=None, date_of=None, duplicates=None, touched=None):
    """-> dict(patients, exams_by_patient, analysis_exam, counts, problems, touched, after); nothing is written.
    P2.3 item 2: patients with a touched exam (touched_codes) are development and never enter the pool; 'touched' reports how many and why
    (counts only); 'after' = development / lockbox patients and exams if this selection were sealed."""
    R = registry or _registry(base); S = {u: st for u, st in R.get("studies", {}).items() if not st.get("retired")}
    dev_codes = {str(c) for c in development_codes}
    dev_p = {st["patient_uuid"] for st in S.values() if st.get("file_key") in dev_codes}
    missing_dev = sorted(dev_codes - {st.get("file_key") for st in S.values()})
    T = touched_codes(base) if touched is None else touched
    why = {}; touched_p = set()
    for st in S.values():
        rs = set().union(*[T.get(x, set()) for x in _study_names(st)])
        if rs and st["patient_uuid"] not in dev_p:
            touched_p.add(st["patient_uuid"])
            for r in rs: why[r] = why.get(r, 0) + 1
    done_out = sorted(st["file_key"] for st in S.values() if st["patient_uuid"] not in dev_p
                      and os.path.exists(os.path.join(base, "review", f"{st['file_key']}_candidates.csv")))
    cand = sorted({st["patient_uuid"] for st in S.values()} - dev_p - touched_p, key=lambda u: hashlib.sha256(f"{SEED}|{u}".encode()).hexdigest())
    pick = cand if n is None else cand[:int(n)]
    exams = {u: sorted(st["file_key"] for st in S.values() if st["patient_uuid"] == u) for u in pick}
    problems = []
    if missing_dev: problems.append(f"{len(missing_dev)} development study code(s) have no identity record")
    unl = sorted(st["file_key"] for st in S.values() if not _linked(st))
    if unl: problems.append(f"{len(unl)} exam(s) without a verified or declared patient link (unlinked report)")
    dup = duplicates if duplicates is not None else _duplicates(base, R)
    if dup: problems.append(f"{dup} open duplicate-patient conflict(s) (duplicate-patient report)")
    done = sorted(set(done_out) | {c for es in exams.values() for c in es if os.path.exists(os.path.join(base, "review", f"{c}_candidates.csv"))})
    if done: problems.append(f"{len(done)} exam(s) outside the development list already have detector output - the seal must come before detection")
    if n is not None and int(n) > len(cand): problems.append(f"n = {n} but only {len(cand)} non-development patient(s)")
    if not pick: problems.append("no non-development patient to seal")
    dfun = date_of or (lambda c: dicom_study_date(base, c))
    analysis = {}
    for u, es in exams.items():
        dated = sorted((dfun(c) or "99999999", c) for c in es)
        analysis[u] = dated[0][1]
        if dated[0][0] == "99999999" and len(es) > 1: problems.append("a lockbox patient with several exams has no readable study date")
    all_p = {st["patient_uuid"] for st in S.values()}; n_lb = sum(len(v) for v in exams.values())
    return dict(patients=pick, exams_by_patient=exams, analysis_exam=analysis, problems=problems,
                counts=dict(development_studies=len(dev_codes), development_patients=len(dev_p), candidates=len(cand), selected=len(pick),
                            lockbox_exams=n_lb),
                touched=dict(patients_excluded=len(touched_p), exams_by_reason=dict(sorted(why.items())), sources=[k for k, _ in TOUCH_SOURCES]),
                after=dict(n_requested=n, development_patients=len(all_p) - len(pick), development_exams=len(S) - n_lb,
                           lockbox_patients=len(pick), lockbox_exams=n_lb, total_patients=len(all_p), total_exams=len(S)))


def _duplicates(base, R):
    """open duplicate-patient conflicts from the registry only: same images under different patient records + unresolved MRN conflicts"""
    S = R.get("studies", {}); n = 0
    for key in ("fingerprint", "dicom_uid_hash"):
        by = {}
        for st in S.values():
            v = str(st.get(key) or "")
            if v and not st.get("retired"): by.setdefault(v, set()).add(st["patient_uuid"])
        n += sum(1 for v in by.values() if len(v) > 1)
    return n + sum(1 for c in R.get("conflicts", []) if c.get("kind") == "mrn_matches_several_patients" and not c.get("resolved"))


def seal_after_import(base, plan_path, by, reason, confirm, development_codes, n=None, registry=None, date_of=None, touched=None):
    T = touched_codes(base) if touched is None else touched
    sel = plan_selection(base, development_codes, n=n, registry=registry, date_of=date_of, touched=T)
    if sel["problems"]:
        raise SealRefused("not sealed: " + "; ".join(sel["problems"]))
    R = registry or _registry(base)
    assert_untouched(base, sel["patients"], registry=R, touched=T)                  # P2.3 item 2: the seal checks again, independently
    dev_codes = {str(c) for c in development_codes}
    dev_p = sorted({st["patient_uuid"] for st in R["studies"].values() if st.get("file_key") in dev_codes
                    or (not st.get("retired") and any(x in T for x in _study_names(st)))})   # touched patients are development (lockbox.seal clash check)
    def extra(salt):
        h = lambda c: hashlib.sha256(f"{salt}|exam:{c}".encode()).hexdigest()
        return dict(selection=dict(seed=SEED, rule=RULE, n_requested=n, **sel["counts"]),
                    exam_hashes=sorted(h(c) for es in sel["exams_by_patient"].values() for c in es),
                    analysis_exam_hashes=sorted(h(c) for c in sel["analysis_exam"].values()),
                    analysis_rule="each lockbox patient's earliest exam (DICOM study date); all of its exams are in the lockbox",
                    reference="the owner's blind free read of the lockbox exams (no ALBUS, no scores)",
                    eligibility=dict(rule="never processed, labelled or used in any experiment (P2.3 item 2)", **sel["touched"],
                                     audit_list_sha256=LB.file_sha256(AUDIT_USED_FILE) if os.path.isfile(AUDIT_USED_FILE) else None))
    return LB.seal(sel["patients"], plan_path, by, reason, confirm, base=base, development_patients=dev_p, extra=extra)


def main(argv=None):
    ap = argparse.ArgumentParser(description="seal the PERCIVAL lockbox (owner only)")
    ap.add_argument("--base", required=True); ap.add_argument("--plan", required=True); ap.add_argument("--by", required=True)
    ap.add_argument("--reason", required=True); ap.add_argument("--confirm", required=True); ap.add_argument("--development-codes", required=True)
    ap.add_argument("--n", type=int, default=None); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    codes = [x.strip() for x in open(a.development_codes) if x.strip()]
    if a.dry_run:
        sel = plan_selection(a.base, codes, n=a.n)
        print(json.dumps(dict(counts=sel["counts"], touched=sel["touched"], after=sel["after"], problems=sel["problems"]), indent=1)); return 0
    rec = seal_after_import(a.base, a.plan, a.by, a.reason, a.confirm, codes, n=a.n)
    print(json.dumps(dict(sealed_at=rec["sealed_at"], n_patients=rec["n_patients"], selection=rec["selection"]), indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
