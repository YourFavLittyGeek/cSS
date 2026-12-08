"""lockbox_seal.py - P2.2 item 7 (2026-12-08): seal the lockbox AFTER the import and the patient de-duplication and BEFORE detection.

Owner decisions: development patients = every patient of the existing 117 exams; the lockbox reference is the owner's blind free read of
the lockbox exams (no ALBUS, no scores).

  selection   the non-development patients of the identity registry, ordered by sha256("percival-lockbox-v1|" + patient uuid); the first
              n (default: all of them) form the lockbox. Seed, rule and counts are recorded in sealed.json.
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
import sys

from . import lockbox as LB

SEED = "percival-lockbox-v1"
RULE = "non-development patients ordered by sha256(seed|patient_uuid); the first n"


class SealRefused(PermissionError):
    pass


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


def plan_selection(base, development_codes, n=None, registry=None, date_of=None, duplicates=None):
    """-> dict(patients, exams_by_patient, analysis_exam, counts, problems); nothing is written"""
    R = registry or _registry(base); S = {u: st for u, st in R.get("studies", {}).items() if not st.get("retired")}
    dev_codes = {str(c) for c in development_codes}
    dev_p = {st["patient_uuid"] for st in S.values() if st.get("file_key") in dev_codes}
    missing_dev = sorted(dev_codes - {st.get("file_key") for st in S.values()})
    cand = sorted({st["patient_uuid"] for st in S.values()} - dev_p, key=lambda u: hashlib.sha256(f"{SEED}|{u}".encode()).hexdigest())
    pick = cand if n is None else cand[:int(n)]
    exams = {u: sorted(st["file_key"] for st in S.values() if st["patient_uuid"] == u) for u in pick}
    problems = []
    if missing_dev: problems.append(f"{len(missing_dev)} development study code(s) have no identity record")
    unl = sorted(st["file_key"] for st in S.values() if not _linked(st))
    if unl: problems.append(f"{len(unl)} exam(s) without a verified or declared patient link (unlinked report)")
    dup = duplicates if duplicates is not None else _duplicates(base, R)
    if dup: problems.append(f"{dup} open duplicate-patient conflict(s) (duplicate-patient report)")
    done = sorted(c for es in exams.values() for c in es if os.path.exists(os.path.join(base, "review", f"{c}_candidates.csv")))
    if done: problems.append(f"{len(done)} lockbox exam(s) already have detector output - the seal must come before detection")
    if n is not None and int(n) > len(cand): problems.append(f"n = {n} but only {len(cand)} non-development patient(s)")
    if not pick: problems.append("no non-development patient to seal")
    dfun = date_of or (lambda c: dicom_study_date(base, c))
    analysis = {}
    for u, es in exams.items():
        dated = sorted((dfun(c) or "99999999", c) for c in es)
        analysis[u] = dated[0][1]
        if dated[0][0] == "99999999" and len(es) > 1: problems.append("a lockbox patient with several exams has no readable study date")
    return dict(patients=pick, exams_by_patient=exams, analysis_exam=analysis, problems=problems,
                counts=dict(development_studies=len(dev_codes), development_patients=len(dev_p), candidates=len(cand), selected=len(pick),
                            lockbox_exams=sum(len(v) for v in exams.values())))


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


def seal_after_import(base, plan_path, by, reason, confirm, development_codes, n=None, registry=None, date_of=None):
    sel = plan_selection(base, development_codes, n=n, registry=registry, date_of=date_of)
    if sel["problems"]:
        raise SealRefused("not sealed: " + "; ".join(sel["problems"]))
    dev_p = sorted({st["patient_uuid"] for st in (registry or _registry(base))["studies"].values() if st.get("file_key") in {str(c) for c in development_codes}})
    def extra(salt):
        h = lambda c: hashlib.sha256(f"{salt}|exam:{c}".encode()).hexdigest()
        return dict(selection=dict(seed=SEED, rule=RULE, n_requested=n, **sel["counts"]),
                    exam_hashes=sorted(h(c) for es in sel["exams_by_patient"].values() for c in es),
                    analysis_exam_hashes=sorted(h(c) for c in sel["analysis_exam"].values()),
                    analysis_rule="each lockbox patient's earliest exam (DICOM study date); all of its exams are in the lockbox",
                    reference="the owner's blind free read of the lockbox exams (no ALBUS, no scores)")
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
        print(json.dumps(dict(counts=sel["counts"], problems=sel["problems"]), indent=1)); return 0
    rec = seal_after_import(a.base, a.plan, a.by, a.reason, a.confirm, codes, n=a.n)
    print(json.dumps(dict(sealed_at=rec["sealed_at"], n_patients=rec["n_patients"], selection=rec["selection"]), indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
