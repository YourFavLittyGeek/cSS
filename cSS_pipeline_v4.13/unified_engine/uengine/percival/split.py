"""split.py (Phase 3D) - the ONE authoritative patient-level split for Percival training and evaluation.

Stored in the project's Percival store: percival/split/vNNN.json (one file per split version) + percival/split/current.json (pointer).
  assignment     patient -> 'test' | 'development'; a patient's partition NEVER changes inside a version (locked). Patients met later
                 are added by the version's rule (salted SHA-256 of the patient id < test fraction) and recorded as additions.
  new version    changing the test fraction needs new_version() (typed confirmation + person + reason). Every patient that was 'test' in
                 the previous version stays 'test' (an evaluated test patient is never moved into development); additional patients may
                 become 'test'. Models record the split version they were trained with.
                 P2.3 (owner decisions 2026-12-09): the ONE exception is release_internal_validation() (typed phrase, name, reason): a new
                 version with the old test group in development; afterwards new_version / balance are refused. The fresh_test cohort and
                 open_final are retired (refused). The final test is the sealed lockbox (lockbox.py), which the split never touches.
  leakage_audit  run on the dataset before training; training refuses to start when it fails: a patient in both partitions, the same
                 examination (image fingerprint) in both, a study held out by another split tool (study_meta.csv 'test', uscore held-out)
                 used for development, an example without a patient, a label that is not expert ground truth, a candidate listed twice.
The rule is the one meta.test_assignment used (salt 'percival-test-cohort-v1'), so existing assignments are reproduced."""
import hashlib, json, os, threading, time

SCHEMA = "percival-split/1.0"
SALT = "percival-test-cohort-v1"
CONFIRM_NEW = "NEW SPLIT VERSION"
_LOCK = threading.Lock()
EXPERT_SOURCES = ("review", "expert_missed_lesion")


class SplitError(ValueError):
    pass


def _dir(store): return os.path.join(store, "split")


def _jl(p, d=None):
    """a missing file -> d. A file that exists but cannot be read stops the run (2026-12-12): it was treated as missing."""
    if not os.path.exists(p): return d
    try:
        with open(p) as f: return json.load(f)
    except (OSError, ValueError) as e:
        raise SplitError(f"{p} exists but cannot be read ({type(e).__name__}: {e}) - restore or remove it, then try again") from e


def _js(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f: json.dump(obj, f, indent=1, sort_keys=True, default=str); f.flush(); os.fsync(f.fileno())
    os.replace(p + ".tmp", p)


def rule(patient, fraction, salt=SALT):
    return int(hashlib.sha256((salt + str(patient)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < fraction


def digest(S): return hashlib.sha256(json.dumps(sorted(S["assignment"].items())).encode()).hexdigest()[:16]


def current(store):
    ptr = _jl(os.path.join(_dir(store), "current.json"))
    return _jl(os.path.join(_dir(store), f"{ptr['version']}.json")) if ptr else None


def _versions(store):
    d = _dir(store)
    return sorted(f[:-5] for f in os.listdir(d) if f.startswith("v") and f.endswith(".json")) if os.path.isdir(d) else []


def create(store, fraction, by, reason, patients=(), carry_test=(), carry=None):
    """a new LOCKED split version (internal; first use or new_version). carry: the assignment policy (+ fresh cohort, log) kept"""
    if not 0.05 <= float(fraction) <= 0.5: raise SplitError("test fraction must be between 0.05 and 0.5")
    v = f"v{len(_versions(store)) + 1:03d}"
    A = {str(p): "test" for p in carry_test}
    for p in patients:
        A.setdefault(str(p), "test" if rule(p, fraction) else "development")
    S = dict(schema=SCHEMA, version=v, created=time.strftime("%Y-%m-%d %H:%M:%S"), by=by, reason=reason, test_fraction=float(fraction), salt=SALT,
             locked=True, carried_test=sorted(str(p) for p in carry_test), assignment=A, additions=[],
             rule=f"patient is 'test' iff sha256(salt + patient)[:8] / 0xFFFFFFFF < {fraction}; previous test patients stay test")
    for k, val in (carry or {}).items():
        if k in ("policy", "fresh", "policy_log"): S[k] = val
    S["assignment_sha256"] = digest(S)
    _js(os.path.join(_dir(store), f"{v}.json"), S); _js(os.path.join(_dir(store), "current.json"), dict(version=v, since=S["created"]))
    return S


def _carry(S): return {k: S[k] for k in ("policy", "fresh", "policy_log") if k in (S or {})}


def partition_of(store, patient, default_fraction=0.2):
    """'test' | 'development' from the authoritative split (created on first use, recorded as such); never changes for a patient"""
    if not patient: return None
    with _LOCK:
        S = current(store) or create(store, default_fraction, "Percival (first use)", "split created automatically at first use")
        p = str(patient)
        if p not in S["assignment"]:
            pol = S.get("policy", "random"); F = S.get("fresh") or {}
            if pol == "development_only": part = "development"
            elif pol == "fresh_test": part = "test" if not F.get("closed") else "development"
            else: part = "test" if rule(p, S["test_fraction"], S.get("salt", SALT)) else "development"
            if pol == "fresh_test" and part == "test": F.setdefault("members", []).append(p)
            S["assignment"][p] = part; S["additions"].append(dict(patient=p, partition=part, policy=pol, at=time.strftime("%Y-%m-%d %H:%M:%S")))
            S["assignment_sha256"] = digest(S); _js(os.path.join(_dir(store), f"{S['version']}.json"), S)
        return S["assignment"][p]


def _refuse_after_release(S):
    """P2.3 item 3: once the internal-validation group was released into development (owner decision 2026-12-09: ONE final test = the sealed
    lockbox), no new internal test group is created by new_version or balance - they would move development patients into a test group."""
    if (S or {}).get("mode") == "released":
        raise SplitError("refused: the internal-validation group was released into development (owner decision: the only final test is the sealed "
                         "lockbox) - a new internal test group is not created")


def new_version(store, fraction, by, reason, confirm):
    if confirm != CONFIRM_NEW: raise PermissionError(f"refused: type exactly '{CONFIRM_NEW}' to confirm")
    if not str(by or "").strip() or not str(reason or "").strip(): raise SplitError("refused: a name and a reason are required")
    with _LOCK:
        old = current(store) or dict(assignment={})
        _refuse_after_release(old)
        keep = [p for p, part in old["assignment"].items() if part == "test"]
        return create(store, fraction, str(by).strip(), str(reason).strip(), patients=sorted(old["assignment"]), carry_test=keep, carry=_carry(old))


CONFIRM_BALANCE = "BALANCE TEST GROUP"
BALANCE_SALT = "percival-test-balance-v1"
MIN_DEV_PER_CLASS = 8          # a balance never leaves fewer development patients of a class than this


def balance_plan(store, classes, frozen=(), min_per_class=5):
    """2026-11-26: a BALANCED test group without hand-picking. classes: {patient: 'css' | 'no_css'} from finished expert reviews (patients
    without a finished review are not moved); frozen: patients a registered model was trained on (never moved to test). Every current test
    patient stays test. For each class short of min_per_class, development patients of that class are added in a fixed hash order
    (salted SHA-256, not chosen by anyone) - never below MIN_DEV_PER_CLASS development patients of the class.
    -> dict(add={patient: class}, before, after, short) - nothing is written"""
    S = current(store) or dict(assignment={})
    A = S["assignment"]; fz = {str(p) for p in frozen}
    test = {p for p, part in A.items() if part == "test"}
    out = dict(add={}, before={}, after={}, short={})
    for c in ("css", "no_css"):
        have = sorted(p for p in test if classes.get(p) == c)
        pool = [p for p, k in classes.items() if k == c and p not in test]
        movable = sorted((p for p in pool if p not in fz), key=lambda p: hashlib.sha256((BALANCE_SALT + p).encode()).hexdigest())
        need = max(0, int(min_per_class) - len(have)); room = max(0, len(pool) - MIN_DEV_PER_CLASS)
        pick = movable[:min(need, room)]
        for p in pick: out["add"][p] = c
        out["before"][c] = len(have); out["after"][c] = len(have) + len(pick)
        if len(have) + len(pick) < min_per_class:
            out["short"][c] = (f"{len(have) + len(pick)} of {min_per_class}: only {len(pool)} development patients of this class"
                               + (f", {len(pool) - len(movable)} of them already used to train a model" if len(pool) != len(movable) else ""))
    out["development_after"] = {c: sum(1 for p, k in classes.items() if k == c and p not in test and p not in out["add"]) for c in ("css", "no_css")}
    return out


def balance(store, classes, by, reason, confirm, frozen=(), min_per_class=5):
    """write the balance as a NEW split version (typed confirmation, person, reason); the previous version is kept"""
    if confirm != CONFIRM_BALANCE: raise PermissionError(f"refused: type exactly '{CONFIRM_BALANCE}' to confirm")
    if not str(by or "").strip() or not str(reason or "").strip(): raise SplitError("refused: a name and a reason are required")
    with _LOCK:
        _refuse_after_release(current(store))
        plan = balance_plan(store, classes, frozen, min_per_class)
        if not plan["add"]: raise SplitError("nothing to balance: " + ("; ".join(f"{c}: {w}" for c, w in plan["short"].items()) or "every class already has enough test patients"))
        old = current(store) or dict(assignment={}, test_fraction=0.2)
        keep = [p for p, part in old["assignment"].items() if part == "test"] + list(plan["add"])
        S = create(store, old.get("test_fraction", 0.2), str(by).strip(), str(reason).strip(), patients=sorted(old["assignment"]), carry_test=keep,
                   carry=_carry(old))
        S.update(mode="balanced", balance=dict(added=plan["add"], before=plan["before"], after=plan["after"], short=plan["short"],
                                              min_per_class=int(min_per_class), salt=BALANCE_SALT, frozen=len(set(frozen)),
                                              rule="current test patients stay test; per class short of the minimum, development patients of that class "
                                                   "with a finished expert review and never used for training are added in salted-SHA-256 order"))
        S["assignment_sha256"] = digest(S)
        _js(os.path.join(_dir(store), f"{S['version']}.json"), S)
        return S


# ------------------------------------------------------------------ 2026-11-26 the user's "mix" (develop first, then ONE fresh test cohort)
# random            new patients: salted-hash rule (about 1 in 5 to test) - the default
# development_only  new patients: development. The patients already in test stay there (the early-warning test group, evaluated at
#                   every milestone).
# fresh_test        EVERY new patient, in the order Percival meets them (consecutive - never chosen by cSS status), goes to the fresh
#                   test cohort until its finished reviews hold FRESH_TARGET patients with cSS AND FRESH_TARGET without; then it closes
#                   and new patients go to development again. The fresh cohort is SEALED: never trained on and never evaluated until
#                   it is closed and opened ONCE (typed confirmation, person, reason).
#
# P2.3 item 2 (owner decision 2026-12-09): ONE final test only = the sealed lockbox (lockbox.py). The fresh_test cohort is RETIRED: it can no
# longer be started and OPEN FINAL TEST is refused (FRESH_RETIRED). Nothing on disk is changed: a fresh record written earlier stays readable
# (fresh_state) and its members stay sealed (sealed() - never trained on), so no data is lost and no protected patient leaks into training.
FRESH_RETIRED = ("retired (owner decision 2026-12-09): there is ONE final test only - the sealed lockbox of never-touched patients; "
                 "the fresh test cohort can no longer be started or opened")
CONFIRM_DEV_ONLY = "NEW PATIENTS TO DEVELOPMENT"
CONFIRM_FRESH = "START FRESH TEST COHORT"
CONFIRM_OPEN = "OPEN FINAL TEST"
FRESH_TARGET = 30


def _who(by, reason):
    if not str(by or "").strip() or not str(reason or "").strip(): raise SplitError("refused: a name and a reason are required")
    return str(by).strip(), str(reason).strip()


def _save_current(store, S):
    S["assignment_sha256"] = digest(S); _js(os.path.join(_dir(store), f"{S['version']}.json"), S)


def set_policy(store, policy, by, reason, confirm, target=FRESH_TARGET):
    """random -> development_only (CONFIRM_DEV_ONLY); development_only -> fresh_test (CONFIRM_FRESH, target patients per class).
    No patient changes partition; recorded in policy_log."""
    by, reason = _who(by, reason)
    with _LOCK:
        S = current(store) or create(store, 0.2, "Percival (first use)", "split created automatically at first use")
        cur = S.get("policy", "random"); now = time.strftime("%Y-%m-%d %H:%M:%S")
        if policy == "development_only":
            if confirm != CONFIRM_DEV_ONLY: raise PermissionError(f"refused: type exactly '{CONFIRM_DEV_ONLY}' to confirm")
            if cur not in ("random", "fresh_test"): raise SplitError(f"refused: the split is already '{cur}'")   # P2.3: also out of the retired fresh_test
        elif policy == "fresh_test":
            raise SplitError("refused: the fresh test cohort is " + FRESH_RETIRED)
            if confirm != CONFIRM_FRESH: raise PermissionError(f"refused: type exactly '{CONFIRM_FRESH}' to confirm")   # noqa (kept for reference)
            if cur != "development_only": raise SplitError("refused: switch new patients to development first (the fresh cohort follows the development phase)")
            if S.get("fresh"): raise SplitError("refused: a fresh test cohort was already started (there is only one final test)")
            t = int(target)
            if t < 10: raise SplitError("refused: the fresh test cohort needs at least 10 patients per class")
            S["fresh"] = dict(started=now, by=by, reason=reason, target_per_class=t, members=[], closed=None, opened=None)
        else: raise SplitError(f"unknown policy {policy!r}")
        S["policy"] = policy; S.setdefault("policy_log", []).append(dict(frm=cur, to=policy, at=now, by=by, reason=reason))
        _save_current(store, S); return S


def fresh_state(store, classes):
    """counts of the fresh cohort from finished reviews; closes it (recorded) once both classes reach the target"""
    with _LOCK:
        S = current(store) or {}; F = S.get("fresh")
        if not F: return None
        mem = list(F.get("members", [])); n = {c: sum(1 for p in mem if classes.get(p) == c) for c in ("css", "no_css")}
        t = F.get("target_per_class", FRESH_TARGET)
        if not F.get("closed") and n["css"] >= t and n["no_css"] >= t:
            F["closed"] = time.strftime("%Y-%m-%d %H:%M:%S"); F["closed_counts"] = dict(n, members=len(mem)); _save_current(store, S)
        return dict(started=F["started"], by=F["by"], target_per_class=t, members=len(mem), css=n["css"], no_css=n["no_css"],
                    unreviewed=sum(1 for p in mem if p not in classes), closed=F.get("closed"), opened=F.get("opened"))


def sealed(store):
    """fresh-cohort patients that may not be trained on or evaluated yet (not opened)"""
    F = (current(store) or {}).get("fresh") or {}
    return set() if F.get("opened") else set(map(str, F.get("members", [])))


def open_final(store, by, reason, confirm):
    """P2.3 item 2: RETIRED - always refused (FRESH_RETIRED). The lockbox is opened once through lockbox.authorize_evaluation instead."""
    raise SplitError("refused: OPEN FINAL TEST is " + FRESH_RETIRED + " (the lockbox is opened once through its own authorisation)")
    by, reason = _who(by, reason)                                                       # noqa: unreachable, kept for reference
    if confirm != CONFIRM_OPEN: raise PermissionError(f"refused: type exactly '{CONFIRM_OPEN}' to confirm")
    with _LOCK:
        S = current(store) or {}; F = S.get("fresh")
        if not F: raise SplitError("refused: no fresh test cohort was started")
        if not F.get("closed"): raise SplitError("refused: the fresh test cohort is not complete yet")
        if F.get("opened"): raise SplitError(f"refused: the final test was already opened ({F['opened']['at']})")
        F["opened"] = dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), by=by, reason=reason); _save_current(store, S); return S


# ------------------------------------------------------------------ P2.3 item 3: release the internal-validation group into development
# What it changes: the module rule "every patient that was 'test' in the previous version stays 'test'" (new_version / balance carry the
# test patients) is deliberately broken ONCE, by the owner: a NEW split version is written in which every patient of the previous version is
# 'development' (mode 'released'); the previous version file is kept unchanged (history: which patients were the internal-validation group,
# the consultation log percival/split/test_consultations.jsonl and the models' recorded split versions stay as they were).
# Why it is allowed: that group was consulted for several model versions and rebalanced by outcome (lockbox.historical_test_status), so it
# was internal validation, never a final test; the owner decided (2026-12-09) that the only final test is the sealed lockbox.
# What stays protected: (1) the lockbox - a separate sealed cohort (lockbox.py: salted hashes, assert_no_lockbox in every training cycle,
# hidden and refused everywhere in the app) - is NOT part of the split and is not touched; (2) members of a fresh test cohort recorded earlier
# stay sealed (sealed()); (3) studies held out by other split tools (held_out_elsewhere) are still refused by leakage_audit; (4) after the
# release new_version / balance are refused (no new internal test group), and new patients go to development (the release requires the
# development_only policy first).
CONFIRM_RELEASE = "RELEASE INTERNAL VALIDATION"


def release_plan(store):
    """-> dict(version, policy, test, development, released) counts only; nothing is written"""
    S = current(store) or dict(assignment={})
    A = S.get("assignment") or {}; F = S.get("fresh") or {}
    fresh = set() if F.get("opened") else set(map(str, F.get("members", [])))
    test = sorted(p for p, part in A.items() if part == "test" and p not in fresh)
    return dict(version=S.get("version"), policy=S.get("policy", "random"), mode=S.get("mode", "hash"), test=len(test),
                development=sum(1 for part in A.values() if part == "development"), released=len(test), fresh_sealed=len(fresh),
                already_released=S.get("mode") == "released")


def release_internal_validation(store, by, reason, confirm):
    """owner action: a NEW split version with the internal-validation (old locked test) group in development. Typed CONFIRM_RELEASE, a name and a
    reason; refused unless new patients already go to development (policy development_only) and unless there is a test group to release.
    Members of an earlier fresh test cohort stay 'test' and sealed. The lockbox is not part of the split and is unaffected."""
    if confirm != CONFIRM_RELEASE: raise PermissionError(f"refused: type exactly '{CONFIRM_RELEASE}' to confirm")
    by, reason = _who(by, reason)
    with _LOCK:
        old = current(store)
        if not old: raise SplitError("refused: there is no split yet - nothing to release")
        if old.get("mode") == "released": raise SplitError("refused: the internal-validation group was already released")
        if old.get("policy", "random") != "development_only":
            raise SplitError("refused: first send new patients to development (policy development_only), otherwise new patients would still go to test")
        F = old.get("fresh") or {}
        fresh = set() if F.get("opened") else set(map(str, F.get("members", [])))
        rel = sorted(p for p, part in old["assignment"].items() if part == "test" and p not in fresh)
        if not rel: raise SplitError("refused: the split has no internal-validation (test) patient to release")
        S = create(store, old.get("test_fraction", 0.2), by, reason, patients=(), carry_test=sorted(fresh), carry=_carry(old))
        S["assignment"] = {p: ("test" if p in fresh else "development") for p in old["assignment"]}
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        S.update(mode="released", carried_test=sorted(fresh),
                 rule="every patient is development (internal-validation group released by the owner); new patients: development; "
                      "members of an earlier fresh test cohort stay test and sealed; the lockbox is a separate sealed cohort",
                 release=dict(at=now, by=by, reason=reason, from_version=old["version"], from_assignment_sha256=old.get("assignment_sha256"),
                              n_released=len(rel), released_digest=hashlib.sha256(json.dumps(rel).encode()).hexdigest()[:16],
                              note="the previous version file is kept unchanged"))
        S.setdefault("policy_log", []).append(dict(frm=old.get("policy", "random"), to=S.get("policy", "development_only"), at=now, by=by,
                                                   reason=f"released {len(rel)} internal-validation patient(s) into development: {reason}"))
        _save_current(store, S)
        return S


def held_out_elsewhere(base):
    """studies other split tools hold out (study_meta.csv split 'test'; uscore study_split held-out roles) - never used for development"""
    out = set()
    p = os.path.join(base, "labels", "study_meta.csv")
    if os.path.exists(p):
        import pandas as pd
        try: d = pd.read_csv(p, dtype=str)
        except pd.errors.EmptyDataError: d = pd.DataFrame()   # an empty file lists no held-out studies
        except (OSError, ValueError) as e:                  # 2026-12-12: was skipped, so its test studies could be used for development
            raise SplitError(f"{p} exists but cannot be read ({type(e).__name__}: {e}) - its held-out studies cannot be checked") from e
        if "split" in d.columns and "study_id" in d.columns: out |= set(d[d.split.str.lower() == "test"].study_id)
    cur = _jl(os.path.join(base, "app_data", "split", "current.json"), {}) or {}
    for k, role in (cur.get("roles") or {}).items():
        if str(role).lower() in ("held_out", "heldout", "test", "held-out"): out.add(k)
    return out


def leakage_audit(examples, fingerprint_of=None, held_out=()):
    """-> dict(passed, errors, checks). examples: dataset examples (study, cand_id, patient, partition, label_source, y)"""
    used = [e for e in examples if e.get("partition") in ("development", "test")]
    errors, by_pat, fps = [], {}, {}
    for e in used: by_pat.setdefault(e.get("patient"), set()).add(e["partition"])
    both = sorted(str(p) for p, s in by_pat.items() if len(s) > 1)
    if both: errors.append(f"patient leakage: {len(both)} patient(s) in both development and test")
    nopat = sorted({e["study"] for e in used if not e.get("patient")})
    if nopat: errors.append(f"{len(nopat)} study(ies) used without a patient identifier")
    if fingerprint_of:
        for st in sorted({e["study"] for e in used}):
            fp = fingerprint_of(st)
            if fp: fps.setdefault(fp, set()).update(e["partition"] for e in used if e["study"] == st)
        dupx = [fp for fp, s in fps.items() if len(s) > 1]
        if dupx: errors.append(f"examination leakage: {len(dupx)} identical examination(s) (image fingerprint) in both partitions")
    ho = sorted({e["study"] for e in used if e["partition"] == "development"} & set(held_out))
    if ho: errors.append(f"{len(ho)} study(ies) held out by another split tool used for development: {', '.join(ho[:5])}")
    notexp = sorted({str(e.get("label_source")) for e in used if e.get("label_source") not in EXPERT_SOURCES})
    if notexp: errors.append(f"labels not from expert review: {notexp}")
    keys = [(e["study"], str(e["cand_id"])) for e in used]; dup = len(keys) - len(set(keys))
    if dup: errors.append(f"{dup} candidate(s) listed twice")
    return dict(passed=not errors, errors=errors, checks=dict(patients=len(by_pat), patients_in_both=len(both), studies=len({e["study"] for e in used}),
                                                              examinations_checked=len(fps), held_out_elsewhere=len(set(held_out)), duplicates=dup,
                                                              audited=time.strftime("%Y-%m-%d %H:%M:%S")))
