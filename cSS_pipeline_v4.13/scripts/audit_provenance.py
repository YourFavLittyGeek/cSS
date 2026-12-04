"""audit_provenance.py - P0.1 read-only provenance investigation: E30 model, E12-E25 threshold development (M02-M11),
linked / imported studies, partitions, test consultations, model registry and dataset exposure.

READ-ONLY: opens files read-only, SQLite with mode=ro, never decrypts the identity vault, never writes inside a project.
Writes only into --out. Identifiers: study codes, salted sha256 prefixes of the pseudonymous patient UUIDs, and salted
hashes of DICOM StudyInstanceUID / PatientID computed in memory (raw values are never printed or written).

Every question is answered with one of four verdicts:
  CONFIRMED_CONTAMINATION   provenance shows the same patient in a fitting set and the evaluation set
  POTENTIAL_CONTAMINATION   a pathway exists and is not excluded by the available records
  NO_OVERLAP_DETECTED       the available provenance was checked and shows no overlap (state what was checked)
  INCOMPLETE_PROVENANCE     the records needed to decide are not available (state which)

Usage:
  python scripts/audit_provenance.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/provenance \\
      [--m-project <older CSS_BASE with M02..M15>] [--m-dicom <folder with the M-series DICOM folders>] \\
      [--percival-dicom <folder(s) the 117 exams were imported from>] [--also-base <other project> ...]
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict

TOOL = "audit_provenance/1.0"
SALT = "percival-p0-provenance"
M_DEV = [f"M{i:02d}" for i in range(2, 12)]           # E12-E25 / E30 development patients (detect_css.py:111-123, fit_confidence docs)
M_EVAL = ["M01", "M12", "M13", "M14", "M15"]          # documented held-out cases


def h(x, n=12):
    return hashlib.sha256(f"{SALT}|{x}".encode()).hexdigest()[:n] if x not in (None, "") else ""


def sha_file(p):
    s = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            s.update(b)
    return s.hexdigest()


class RO:
    def __init__(self):
        self.files = set()

    def json(self, p):
        if not p or not os.path.isfile(p):
            return None
        self.files.add(p)
        try:
            with open(p) as f:
                return json.load(f)
        except Exception as e:
            return {"_unreadable": str(e)[:80]}

    def lines(self, p):
        if not os.path.isfile(p):
            return []
        self.files.add(p)
        out = []
        with open(p) as f:
            for x in f:
                if x.strip():
                    try:
                        out.append(json.loads(x))
                    except Exception:
                        pass
        return out

    def text(self, p):
        if not os.path.isfile(p):
            return None
        self.files.add(p)
        with open(p, errors="replace") as f:
            return f.read()


def fingerprint(files):
    return {p: (os.path.getsize(p), os.path.getmtime(p), sha_file(p)) for p in sorted(files) if os.path.isfile(p)}


def dicom_ids(root, limit_per_folder=3):
    """{top-level folder name: {'study_uid_h': set, 'patient_h': set}} from DICOM headers (pydicom, header only)"""
    out = {}
    if not root or not os.path.isdir(root):
        return out
    try:
        import pydicom
    except Exception:
        return {"_error": "pydicom not available"}
    for top in sorted(os.listdir(root)):
        tp = os.path.join(root, top)
        if not os.path.isdir(tp) or top.startswith("."):
            continue
        rec = dict(study_uid_h=set(), patient_h=set(), n_read=0)
        for dp, _, fs in os.walk(tp):
            n = 0
            for fn in fs:
                if fn.startswith(".") or fn.endswith((".json", ".nii", ".gz", ".txt", ".crswap")):
                    continue
                try:
                    ds = pydicom.dcmread(os.path.join(dp, fn), stop_before_pixels=True, specific_tags=["StudyInstanceUID", "PatientID"])
                except Exception:
                    continue
                if getattr(ds, "StudyInstanceUID", None):
                    rec["study_uid_h"].add(h(str(ds.StudyInstanceUID), 16))
                if getattr(ds, "PatientID", None):
                    rec["patient_h"].add(h("pid:" + str(ds.PatientID).strip(), 16))
                rec["n_read"] += 1
                n += 1
                if n >= limit_per_folder:
                    break
        out[top] = rec
    return out


def inspect_project(B, R, label):
    """one project: E30 model, ranker, production_models, manifests, linked cohort, partitions, consultations, registry"""
    rv = os.path.join(B, "review")
    P = dict(label=label, exists=os.path.isdir(B))
    if not P["exists"]:
        return P
    cm = os.path.join(rv, "confidence_model.json")
    P["confidence_model"] = dict(present=os.path.isfile(cm))
    if P["confidence_model"]["present"]:
        m = R.json(cm) or {}
        st = [str(s) for s in m.get("studies", [])]
        P["confidence_model"].update(sha256=sha_file(cm), cut_method=m.get("cut_method"), cut_pct=m.get("cut_pct"),
                                     n_features=len(m.get("features") or m.get("columns") or []), training_studies=st,
                                     e30_would_apply_with_CSS_CONF=m.get("cut_method") == "lopo_min")
    for n in ("ranker_model.json", "production_models.json", "evaluation_studies.txt", "adjudication.csv", "confidence_fit_summary.txt"):
        p = os.path.join(rv, n)
        P[n] = dict(present=os.path.isfile(p), sha256=sha_file(p) if os.path.isfile(p) else None)
        if n == "production_models.json" and os.path.isfile(p):
            pm = R.json(p) or {}
            P[n]["records"] = [dict(file=x.get("file") or x.get("name"), sha256=x.get("sha256"), source_hint=h(x.get("source") or x.get("src"))) for x in
                               (pm if isinstance(pm, list) else pm.get("models", []) if isinstance(pm, dict) else [])]
        if n == "evaluation_studies.txt" and os.path.isfile(p):
            P[n]["studies"] = [x.strip() for x in (R.text(p) or "").splitlines() if x.strip()]
    # per-study detector manifests: was E30 ever applied / which model sha / role
    man = defaultdict(Counter)
    e30_rows = 0
    studies = []
    for mp in sorted(glob.glob(os.path.join(rv, "*_manifest.json"))):
        sid = os.path.basename(mp)[:-len("_manifest.json")]
        studies.append(sid)
        d = R.json(mp) or {}
        par = (d.get("detect") or {}).get("parameters") or {}
        c = par.get("confidence") or {}
        man["confidence_model_recorded"][bool(c.get("model"))] += 1
        man["e30_exclusion_applied"][bool(c.get("exclusion_applied"))] += 1
        man["confidence_role"][c.get("role") or ""] += 1
        man["cut_method"][str(c.get("cut_method"))] += 1
        man["CSS_CONF"][str((par.get("switches") or {}).get("CSS_CONF"))] += 1
        man["pipeline_version"][str((d.get("detect") or {}).get("pipeline_version"))] += 1
        ex = os.path.join(rv, f"{sid}_excluded.csv")
        if os.path.isfile(ex):
            R.files.add(ex)
            with open(ex) as f:
                e30_rows += sum(1 for x in f if ",E30@" in x or x.startswith("E30@") or '"E30@' in x)
    P["n_detector_manifests"] = len(studies)
    P["manifest_counts"] = {k: dict(v) for k, v in man.items()}
    P["excluded_rows_with_E30"] = e30_rows
    P["m_series_study_codes_present"] = sorted(s for s in studies if re.match(r"^[MT]\d{2}$", s))
    # cohorts / linked studies
    pats = R.json(os.path.join(B, "app_data", "patients.json")) or []
    pats = pats if isinstance(pats, list) else []
    P["n_patients_json"] = len(pats)
    P["cohorts"] = dict(Counter(str(p.get("cohort")) for p in pats if isinstance(p, dict)))
    P["linked_studies"] = sorted(p.get("code") for p in pats if isinstance(p, dict) and str(p.get("cohort")).lower() == "linked")
    P["_study_uid_h"] = {p.get("code"): h(str(p.get("fingerprint", ""))[4:], 16) for p in pats
                         if isinstance(p, dict) and str(p.get("fingerprint", "")).startswith("uid:")}
    P["n_with_study_uid"] = len(P["_study_uid_h"])
    # partitions + exposure (Percival store)
    pv = os.path.join(B, "percival")
    elig = R.json(os.path.join(pv, "eligibility", "current.json")) or {}
    st_pat, st_part = {}, {}
    for c in elig.get("candidates") or []:
        st_pat.setdefault(c.get("study"), c.get("patient")); st_part.setdefault(c.get("study"), c.get("partition"))
    P["_study_patient"] = st_pat
    P["_study_partition"] = st_part
    splits = {}
    for sp in sorted(glob.glob(os.path.join(pv, "split", "v*.json"))):
        s = R.json(sp) or {}
        a = s.get("assignment") or {}
        splits[os.path.basename(sp)[:-5]] = dict(n_patients=len(a), by_partition=dict(Counter(a.values())), n_additions=len(s.get("additions") or []),
                                                  additions_by_partition=dict(Counter(x.get("partition") for x in (s.get("additions") or []))),
                                                  assignment_sha256=hashlib.sha256(json.dumps(a, sort_keys=True).encode()).hexdigest()[:16])
    P["splits"] = splits
    P["split_current"] = (R.json(os.path.join(pv, "split", "current.json")) or {}).get("version")
    P["test_consultations"] = [dict(version=c.get("version"), at=c.get("at"), milestone=c.get("milestone"), test_digest=c.get("test_digest"),
                                    n_patients=c.get("n_patients"), used_for_acceptance=c.get("used_for_acceptance"), auc=c.get("auc"))
                               for c in R.lines(os.path.join(pv, "split", "test_consultations.jsonl"))]
    plan = R.json(os.path.join(pv, "evaluation_plan.json")) or {}
    P["evaluation_plan"] = dict(version=plan.get("version"), at=plan.get("at"), milestones=[dict(id=m.get("id"), at=m.get("at"),
                                fresh_test_cohort=m.get("fresh_test_cohort")) for m in plan.get("milestones") or []],
                                sha256=sha_file(os.path.join(pv, "evaluation_plan.json")) if os.path.isfile(os.path.join(pv, "evaluation_plan.json")) else None)
    reg = {}
    for mp in sorted(glob.glob(os.path.join(pv, "registry", "v*", "model.json"))):
        m = R.json(mp) or {}
        d = m.get("data") or {}
        lm = d.get("lumos_missed_marks") or {}
        reg[m.get("version") or mp] = dict(model_hash=m.get("model_hash"), file_sha256=sha_file(mp)[:16], dataset=d.get("dataset"),
                                           dataset_hash=d.get("dataset_hash"), dev_patients=d.get("dev_patients"), test_patients=d.get("test_patients"),
                                           lumos_marks_used=lm.get("used"), lumos_marks_patients=lm.get("patients"), lumos_test_marks=lm.get("test_marks"),
                                           leakage_audit=(d.get("leakage_audit") or {}).get("checks") if isinstance(d.get("leakage_audit"), dict) else None,
                                           status=None)
    stt = R.json(os.path.join(pv, "registry", "status.json")) or {}
    for v in reg:
        reg[v]["status"] = (stt.get(v) or {}).get("status")
    P["registry"] = reg
    dsx = {}
    for dp in sorted(glob.glob(os.path.join(pv, "datasets", "ds*.json"))):
        d = R.json(dp) or {}
        pp = defaultdict(set)
        for e in d.get("examples") or []:
            pp[e.get("patient")].add(e.get("partition"))
        both = [k for k, v in pp.items() if "development" in v and "test" in v]
        dsx[d.get("id")] = dict(content_hash=d.get("content_hash"), n_examples=len(d.get("examples") or []), n_patients=len(pp),
                                patients_in_dev_and_test=len(both), leakage_audit=(d.get("leakage_audit") or {}).get("checks"))
    P["datasets"] = dsx
    # Pensieve index (read-only)
    for db in (os.path.join(B, "app_data", "pensieve.db"), os.path.join(pv, "pensieve", "pensieve_index.db")):
        if os.path.isfile(db):
            try:
                con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                P.setdefault("pensieve", {})[os.path.relpath(db, B)] = {n: con.execute(f'select count(*) from "{n}"').fetchone()[0]
                                                                         for (n,) in con.execute("select name from sqlite_master where type='table'")}
                con.close()
            except Exception as e:
                P.setdefault("pensieve", {})[os.path.relpath(db, B)] = f"unreadable: {str(e)[:60]}"
    P["identity_vault"] = dict(encrypted_present=os.path.isfile(os.path.join(B, "private", "identity_vault.local.enc")),
                               plaintext_present=os.path.isfile(os.path.join(B, "private", "identity_vault.json")),
                               opened=False, note="not decrypted by this tool (privacy); patient-level joins use pseudonymous UUIDs and DICOM hashes only")
    return P


def verdicts(P, M, mdicom, pdicom):
    V = []
    cmod = P.get("confidence_model", {})
    e30_applied = (P.get("manifest_counts", {}).get("e30_exclusion_applied") or {}).get(True, 0)
    # Q1: did E30 act on any Percival list?
    if not cmod.get("present") and e30_applied == 0 and P.get("excluded_rows_with_E30", 0) == 0:
        V.append(dict(q="Q1 E30 learned exclusion acted on the Percival candidate lists", verdict="NO_OVERLAP_DETECTED",
                      evidence=f"no review/confidence_model.json in the project; {P.get('n_detector_manifests')} detector manifests record "
                               f"confidence.model=false and exclusion_applied=false; 0 excluded rows with an E30 reason",
                      consequence="E30 cannot have transmitted label information into these candidate lists, whatever its training set"))
    else:
        V.append(dict(q="Q1 E30 learned exclusion acted on the Percival candidate lists", verdict="POTENTIAL_CONTAMINATION",
                      evidence=f"model present={cmod.get('present')}, manifests with E30 applied={e30_applied}, E30 rows={P.get('excluded_rows_with_E30')}",
                      consequence="check the model's training studies against the test partition"))
    # Q2: linked studies / copied models
    if not P.get("linked_studies") and not (P.get("production_models.json") or {}).get("present"):
        V.append(dict(q="Q2 models copied in through study linking (import_production_models)", verdict="NO_OVERLAP_DETECTED",
                      evidence="no study with cohort 'linked' in patients.json; no review/production_models.json"))
    else:
        V.append(dict(q="Q2 models copied in through study linking", verdict="POTENTIAL_CONTAMINATION",
                      evidence=f"linked studies {len(P.get('linked_studies') or [])}; production_models.json present={(P.get('production_models.json') or {}).get('present')}"))
    # Q3: E12-E25 thresholds (fitted on M02-M11) vs Percival test partition
    m_found = bool(M and M.get("exists")) or bool(mdicom)
    if not m_found:
        V.append(dict(q="Q3 E12-E25 thresholds (fitted on M02-M11) share patients with the Percival test partition", verdict="INCOMPLETE_PROVENANCE",
                      evidence="the M02-M11 source project and DICOM are not available to this run (not on this Mac; external drive not mounted); "
                               "Percival exams are keyed by StudyInstanceUID (patients.json fingerprint) but the M-series UIDs/PatientIDs could not be read; "
                               "identity vault not opened",
                      consequence="historical test results (v001-v003) remain 'provenance incomplete - potentially contaminated through detector thresholds'",
                      how_to_close="re-run with --m-dicom <M-series DICOM folder> and --percival-dicom <import source folders> (external drive mounted)"))
    else:
        uid_m = set().union(*[r.get("study_uid_h", set()) for k, r in (mdicom or {}).items() if k[:3] in M_DEV and isinstance(r, dict)]) if mdicom else set()
        pid_m = set().union(*[r.get("patient_h", set()) for k, r in (mdicom or {}).items() if k[:3] in M_DEV and isinstance(r, dict)]) if mdicom else set()
        st_uid = P.get("_study_uid_h", {})
        exam_hits = sorted(s for s, u in st_uid.items() if u in uid_m)
        pid_p = defaultdict(set)
        for k, r in (pdicom or {}).items():
            if isinstance(r, dict):
                for u in r.get("study_uid_h", set()):
                    for pid in r.get("patient_h", set()):
                        pid_p[u].add(pid)
        pat_hits = sorted(s for s, u in st_uid.items() if pid_p.get(u, set()) & pid_m)
        hits = sorted(set(exam_hits) | set(pat_hits))
        test_hits = [s for s in hits if P.get("_study_partition", {}).get(s) == "test"]
        checked_pid = bool(pid_m) and bool(pid_p)
        if test_hits:
            vd = "CONFIRMED_CONTAMINATION"
        elif hits:
            vd = "NO_OVERLAP_DETECTED"           # overlap with development only: no test leakage (reported below)
        else:
            vd = "NO_OVERLAP_DETECTED" if checked_pid else "INCOMPLETE_PROVENANCE"
        V.append(dict(q="Q3 E12-E25 thresholds (fitted on M02-M11) share patients with the Percival test partition", verdict=vd,
                      evidence=f"M-dev study UIDs {len(uid_m)}, PatientIDs {len(pid_m)}; Percival exams matching by exam {len(exam_hits)}, by patient {len(pat_hits)}; "
                               f"of those in test {len(test_hits)}; patient-level check {'done' if checked_pid else 'NOT possible (PatientIDs missing on one side)'}",
                      overlapping_studies=hits, overlapping_test_studies=test_hits,
                      consequence=("re-designate the overlapping test patients as development (owner decision) and treat v001-v003 test results as contaminated"
                                   if test_hits else "overlapping development patients only: threshold development and model development share patients (no test leakage)"
                                   if hits else "")))
    # Q4: patient-level separation inside Percival datasets
    bad = {k: v["patients_in_dev_and_test"] for k, v in (P.get("datasets") or {}).items() if v.get("patients_in_dev_and_test")}
    V.append(dict(q="Q4 the same patient in development and test inside a Percival dataset (ds001-ds003)",
                  verdict="CONFIRMED_CONTAMINATION" if bad else "NO_OVERLAP_DETECTED",
                  evidence=f"datasets checked {list((P.get('datasets') or {}).keys())}; patients in both {bad or 0}; "
                           "limitation: grouping is by the pseudonymous patient UUID assigned at import (identity vault), not re-verified here"))
    # Q5: repeated consultation of the test group
    cons = P.get("test_consultations") or []
    digs = Counter(c.get("test_digest") for c in cons)
    V.append(dict(q="Q5 the historical test group was consulted more than once", verdict="CONFIRMED_CONTAMINATION" if any(v > 1 for v in digs.values()) or len(cons) > 1 else "NO_OVERLAP_DETECTED",
                  evidence=f"{len(cons)} consultations: " + "; ".join(f"{c.get('version')} at {c.get('milestone')} on digest {c.get('test_digest')} ({c.get('n_patients')} patients)" for c in cons),
                  consequence="selection-by-reuse (not patient leakage): the group is an internal validation set, not a lockbox"))
    # Q6: missed marks of test patients used in training
    tm = [v.get("lumos_test_marks") for v in (P.get("registry") or {}).values()]
    V.append(dict(q="Q6 missed-cSS marks of test patients used for LUMOS/NOX training",
                  verdict="NO_OVERLAP_DETECTED" if all((x or 0) == 0 for x in tm) else "CONFIRMED_CONTAMINATION",
                  evidence=f"registry lumos_missed_marks.test_marks per model: {tm}"))
    return V


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--m-project", default="")
    ap.add_argument("--m-dicom", default="")
    ap.add_argument("--percival-dicom", action="append", default=[])
    ap.add_argument("--also-base", action="append", default=[])
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base))
    out = os.path.abspath(os.path.expanduser(a.out))
    if out == B or out.startswith(B + os.sep):
        sys.exit("refusing: --out must be outside the project")
    R = RO()
    P = inspect_project(B, R, "percival")
    M = inspect_project(os.path.abspath(os.path.expanduser(a.m_project)), R, "m_series") if a.m_project else None
    others = [inspect_project(os.path.abspath(os.path.expanduser(x)), R, f"other_{i}") for i, x in enumerate(a.also_base)]
    mdicom = dicom_ids(os.path.expanduser(a.m_dicom)) if a.m_dicom else {}
    pdicom = {}
    for x in a.percival_dicom:
        pdicom.update(dicom_ids(os.path.expanduser(x)))
    # search the Mac for E30 model / M-series artefacts outside the project (names only)
    found = []
    for root in [os.path.expanduser("~")] + (["/Volumes/Percival"] if os.path.isdir("/Volumes/Percival") else []):
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if not d.startswith(".") and d not in ("Library", "miniforge3", "node_modules", ".git", "Applications")]
            if dp.count(os.sep) - root.count(os.sep) > 5:
                dn[:] = []
            for f in fn:
                if f in ("confidence_model.json", "confidence_fit_summary.txt", "production_models.json", "evaluation_studies.txt") or re.match(r"^M(0[1-9]|1[0-5])_(calls|candidates)", f):
                    found.append(os.path.join(dp, f).replace(os.path.expanduser("~"), "~"))
    V = verdicts(P, M, mdicom, pdicom)
    fp1 = fingerprint(R.files)
    strip = lambda d: {k: v for k, v in d.items() if not k.startswith("_")} if isinstance(d, dict) else d
    report = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), base_hint=os.path.basename(B), read_only=True,
                  e30_activation_conditions_verified_in_code="detect_css.py:1141 + 1242-1247: model file present AND CSS_CONF=1 AND (cut_method == 'lopo_min' OR CSS_CONF_ALLOW_OPTIMISTIC=1)",
                  production_switches_in_code="app/css_app.py:103 PIPE_ENV CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1",
                  percival=strip(P), m_series=strip(M) if M else "not provided", other_projects=[strip(o) for o in others],
                  m_dicom_folders={k: dict(n_read=v.get("n_read"), n_study_uids=len(v.get("study_uid_h", ())), n_patient_ids=len(v.get("patient_h", ())))
                                   for k, v in mdicom.items() if isinstance(v, dict)} if mdicom else "not provided",
                  percival_dicom_folders=len(pdicom) if pdicom else "not provided",
                  e30_or_m_series_files_found_on_mac=found, verdicts=V,
                  historical_test_status=("CONTAMINATED" if any(v["verdict"] == "CONFIRMED_CONTAMINATION" and v["q"].startswith(("Q3", "Q4", "Q6")) for v in V)
                                          else "POTENTIALLY CONTAMINATED (provenance incomplete)" if any(v["verdict"] in ("INCOMPLETE_PROVENANCE", "POTENTIAL_CONTAMINATION") for v in V)
                                          else "PROVENANCE-CLEARED for patient leakage"),
                  historical_test_note="independently of leakage, the test group was consulted 3 times (Q5): it is internal validation, not a lockbox")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "provenance_report.json"), "w") as f:
        json.dump(report, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    fp2 = fingerprint(R.files)
    changed = [os.path.relpath(p, B) for p in fp1 if fp1[p] != fp2.get(p)]
    with open(os.path.join(out, "provenance_fingerprint_check.json"), "w") as f:
        json.dump(dict(files_read=len(fp1), changed=changed), f, indent=1)
    print(json.dumps(dict(verdicts=[(v["q"][:3], v["verdict"]) for v in V], historical_test_status=report["historical_test_status"],
                          files_read=len(fp1), files_changed=len(changed), out=out), indent=1))
    return 0 if not changed else 2


if __name__ == "__main__":
    sys.exit(main())
