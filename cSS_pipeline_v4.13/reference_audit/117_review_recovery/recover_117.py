"""recover_117.py - P0.2: recover and qualify the expert-reviewed examinations of a Percival project. READ-ONLY.

Reads (never writes) <base>/review, <base>/percival, <base>/app_data/patients.json, <base>/data and the NIfTI masks of
corrected outlines, and writes the recovery inventory ONLY into --out:

  manifest_full.json        every exam, every field (LOCAL ONLY: contains review times and per-exam outcome counts)
  manifest_117.json/.csv    committed form: availability, provenance, exposure and eligibility (no grades, no names)
  missed_marks.csv          one row per expert missed-cSS mark (study code, location in voxels/mm, plane/slice, shape,
                            recorded detector fate, source-supported miss class, training use)
  corrected_outlines.csv    one row per expert-corrected outline (format, slices, voxel size, start outline, Dice vs extent/core)
  summary.json              aggregate counts used by the reports
  fingerprint_before/after  sha256 of every file read, to PROVE nothing was modified

Principles enforced: missing is not negative; candidate-assisted review is not an independent free read; corrected
outlines are expert-corrected AI segmentations (anchored); unknown stays unknown.
Patient keys are written as salted sha256 prefixes of the pseudonymous UUIDs; the identity vault is never opened.

Usage: python recover_117.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/recovery [--reviewer-label R1]
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "scripts")))
import albus_rules as AR  # noqa: E402

TOOL = "recover_117/1.0"
SALT = "percival-p0-117"
MARK_SAVE_FIX = "2026-11-25 20:49:38"      # commit 01e95bc: missed-cSS marks were never saved before this build
FIRST_SAVED_MARK_HINT = None               # filled from the data
POSITIVE = {"cSS"}
NEGATIVE_CALLS = {"Vessel", "Vein", "Normal", "Artifact", "Microbleed"}
SPECIAL = {"Near ICH"}                     # cSS-like but outside the CAA count: neither accepted nor rejected
UNCERTAIN = {"Unsure", "U"}


def phash(uuid):
    return "P-" + hashlib.sha256(f"{SALT}|{uuid}".encode()).hexdigest()[:10] if uuid else ""


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Reader:
    """every read goes through here so the before/after fingerprint covers exactly the files used"""
    def __init__(self):
        self.files = set()

    def json(self, p):
        if not os.path.exists(p):
            return None
        self.files.add(p)
        try:
            with open(p) as f:
                return json.load(f)
        except Exception:
            return None

    def csv(self, p):
        if not os.path.exists(p):
            return None
        self.files.add(p)
        with open(p, newline="") as f:
            return list(csv.DictReader(f))

    def lines(self, p):
        if not os.path.exists(p):
            return None
        self.files.add(p)
        out = []
        with open(p) as f:
            for x in f:
                x = x.strip()
                if x:
                    try:
                        out.append(json.loads(x))
                    except Exception:
                        out.append({"_unparsed": True})
        return out

    def nifti(self, p):
        if not os.path.exists(p):
            return None
        self.files.add(p)
        import nibabel as nib
        im = nib.load(p)
        return im


def fingerprint(files):
    return {p: dict(sha256=sha(p), size=os.path.getsize(p), mtime=os.path.getmtime(p)) for p in sorted(files) if os.path.exists(p)}


# ---- miss classification from the recorded detector fate (only what the text supports)
# distinctive opening words of every production reason text (albus_rules.reason_text); longest prefix wins
REASON_PREFIX = [("E1", "infratentorial / tentorial interface"), ("E2", "basal cisterns"), ("E3", "skull base (lowest 20 %"),
                 ("E4", "speck ("), ("E15", "skull band:"), ("E12", "extent: one connected object"), ("E16", "ventricle / choroid"),
                 ("E17", "outside the cortex: most of it"), ("E20", "skull-backed and larger"), ("E19", "skull-backed and darker"),
                 ("E21", "skull-backed and off the cortex"), ("E18", "ill-defined (edge contrast"), ("E26", "outside cortex and sulci"),
                 ("E27", "Sylvian fissure:"), ("E28", "compact 3-D ball"), ("E29", "round 3-D tube"), ("E25", "interhemispheric fissure:"),
                 ("E13", "midline: in the interhemispheric"), ("E22", "midline sheet:"), ("E24", "skull-base cortex zone"),
                 ("E14", "orbitofrontal air-bone"), ("E5", "vein: tubular"), ("E6", "vessel: continues as a tube"), ("E7", "off the cortex:"),
                 ("E8", "skull-base susceptibility artifact"), ("E9", "faint / ill-defined"), ("E10", "calcification:"),
                 ("E11", "cluster of microbleeds"), ("E30", "low confidence (")]
# the reviewer shortens some reasons in the fate text (e.g. "skull base" for E24/E3/E8): those stay ambiguous
SHORT_FORMS = {"skull base": "E3|E8|E24 (short form in the fate text)"}


def rule_from_reason(text):
    """map a recorded exclusion reason (as quoted in the missed mark's detector_fate) back to its rule id"""
    t = (text or "").strip()
    hits = [(len(pre), r) for r, pre in REASON_PREFIX if t.startswith(pre)]
    if hits:
        return max(hits)[1]
    return SHORT_FORMS.get(t.rstrip(". "), "unmapped")


def classify_fate(fate):
    """-> (miss_class, detail). Classes (P0 brief 6.4): candidate_generation_failure / generation_gate / excluded_by_rule /
    overlaps_shown_candidate / mixed / unclassified. Fragmentation, merging, orientation and signal causes are NOT
    assigned from the fate text: it does not establish them."""
    f = (fate or "").strip()
    if not f:
        return "unclassified", "no detector fate recorded"
    parts = [p.strip() for p in f.split(";") if p.strip()]
    kinds, rules, shown = set(), [], []
    for p in parts:
        if p.startswith("not generated"):
            kinds.add("candidate_generation_failure")
        elif p.startswith("below a generation gate"):
            kinds.add("generation_gate")
        elif p.startswith("excluded object"):
            kinds.add("excluded_by_rule")
            m = re.match(r"excluded object \d+: (.*)", p)
            rules.append(rule_from_reason(m.group(1) if m else ""))
        elif p.startswith("overlaps shown candidate"):
            kinds.add("overlaps_shown_candidate")
            shown += re.findall(r"#(\d+)", p)
        else:
            kinds.add("unclassified")
    if len(kinds) == 1:
        k = next(iter(kinds))
    else:
        k = "mixed:" + "+".join(sorted(kinds))
    return k, dict(rules=[r for r in rules if r], shown=shown)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--reviewer-label", default="R1")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base))
    out = os.path.abspath(os.path.expanduser(a.out))
    if out.startswith(B + os.sep) or out == B:
        sys.exit("refusing: --out must be outside the project")
    os.makedirs(out, exist_ok=True)
    R = Reader()
    rv = os.path.join(B, "review")

    finals = sorted(glob.glob(os.path.join(rv, "*_final_*.json")))
    reviewers = Counter(re.sub(r"^.*_final_(.*)\.json$", r"\1", p) for p in finals)
    studies = sorted({re.sub(r"_final_.*$", "", os.path.basename(p)) for p in finals})
    rev_alias = {name: (a.reviewer_label if i == 0 else f"R{i + 1}") for i, (name, _) in enumerate(reviewers.most_common())}

    # ---- project-level records
    pats = {p["code"]: p for p in (R.json(os.path.join(B, "app_data", "patients.json")) or []) if isinstance(p, dict) and p.get("code")}
    elig = R.json(os.path.join(B, "percival", "eligibility", "current.json")) or {}
    st_pat, st_part = {}, {}
    for c in elig.get("candidates") or []:
        st_pat.setdefault(c["study"], c.get("patient")); st_part.setdefault(c["study"], c.get("partition"))
    split_cur = (R.json(os.path.join(B, "percival", "split", "current.json")) or {}).get("version")
    split = R.json(os.path.join(B, "percival", "split", f"{split_cur}.json")) if split_cur else None
    pat_part = (split or {}).get("assignment") or {}
    ds_use = defaultdict(dict)       # study -> {dataset: set(split)}
    ds_pat = {}
    for p in sorted(glob.glob(os.path.join(B, "percival", "datasets", "ds*.json"))):
        d = R.json(p) or {}
        for e in d.get("examples") or []:
            ds_use[e["study"]].setdefault(d.get("id"), set()).add(e.get("split") or e.get("partition") or "unassigned")
            ds_pat.setdefault(e["study"], e.get("patient"))
    history = R.json(os.path.join(B, "percival", "history.json")) or []
    trained = {h.get("version"): h.get("dataset") for h in history if isinstance(h, dict)}
    models = {}
    for p in sorted(glob.glob(os.path.join(B, "percival", "registry", "v*", "model.json"))):
        m = R.json(p) or {}
        d = m.get("data") or {}
        models[m.get("version") or os.path.basename(os.path.dirname(p))] = dict(
            dataset=d.get("dataset"), marks_studies=set(((d.get("lumos_missed_marks") or {}).get("studies") or [])),
            marks_used=(d.get("lumos_missed_marks") or {}).get("used"), test_patients=d.get("test_patients"))
    consult = R.lines(os.path.join(B, "percival", "split", "test_consultations.jsonl")) or []
    grades = {r.get("study_id"): r for r in (R.csv(os.path.join(rv, "radiologist_grades.csv")) or [])}

    exams, marks_rows, outline_rows = [], [], []
    first_mark = None
    for sid in studies:
        e = dict(study=sid)
        fin_p = [p for p in finals if os.path.basename(p).startswith(sid + "_final_")]
        fin = R.json(fin_p[0]) or {}
        rname = re.sub(r"^.*_final_(.*)\.json$", r"\1", fin_p[0])
        e["reviewer"] = rev_alias.get(rname, "R?")
        e["n_final_reviews"] = len(fin_p)
        man = R.json(os.path.join(rv, f"{sid}_manifest.json")) or {}
        qc = R.json(os.path.join(rv, f"{sid}_qc.json")) or {}
        det = man.get("detect") or {}
        par = det.get("parameters") or {}
        env = det.get("environment") or {}
        pr = pats.get(sid, {})
        uuid = st_pat.get(sid) or ds_pat.get(sid)
        e["patient_key"] = phash(uuid)
        e["patient_grouping"] = "resolved" if uuid else "unresolved"
        part = st_part.get(sid) or (pat_part.get(uuid) if uuid else None)
        e["partition"] = part or "unknown"
        # MRI source
        swi = os.path.join(B, "data", f"{sid}_swi.nii")
        swi_gz = swi + ".gz"
        pen = R.json(os.path.join(rv, f"{sid}_pensieve.json"))
        if os.path.exists(swi) or os.path.exists(swi_gz):
            e["mri_source"] = "available (on this Mac)"
        elif pen:
            e["mri_source"] = "inaccessible (moved to the Pensieve store; drive not mounted)"
        else:
            e["mri_source"] = "missing"
        e["mri_sha256_recorded"] = bool(((det.get("inputs") or {}).get("swi") or {}).get("sha256"))
        acq = qc.get("acquisition") or {}
        vox = qc.get("voxel_mm") or []
        e["acquisition"] = dict(sequence=acq.get("sequence"), manufacturer=acq.get("manufacturer"), field_T=acq.get("field_T"),
                                TE_ms=acq.get("TE_ms"), acq_dim=acq.get("acq_dim"), voxel_mm=vox,
                                slice_class=(None if not vox else ("<=1.3" if max(vox) <= 1.3 else "<=2.1" if max(vox) <= 2.1 else ">2.1")))
        e["anatomy"] = det.get("anatomy") or qc.get("anatomy")
        e["qc_status"] = det.get("qc_status")
        e["registration_ok"] = qc.get("registration_ok")
        # versions
        e["albus_version"] = f"detect_css {det.get('pipeline_version')} (rules {AR.RULESET})" if det else "unknown"
        e["percival_build_at_detection"] = (env.get("build") or "unknown")[:60]
        e["detector_switches"] = {k: v for k, v in (par.get("switches") or {}).items() if v}
        e["e30_applied"] = bool((par.get("confidence") or {}).get("exclusion_applied"))
        e["e30_model_present"] = bool((par.get("confidence") or {}).get("model"))
        e["v53_active"] = bool(par.get("v53"))
        e["detect_refused_history"] = bool(man.get("detect_refused"))
        # candidate lists
        kept = R.csv(os.path.join(rv, f"{sid}_candidates.csv"))
        excl = R.csv(os.path.join(rv, f"{sid}_excluded.csv"))
        e["original_albus_candidates"] = "available" if kept is not None and os.path.exists(os.path.join(rv, f"{sid}_candidates.nii.gz")) else "missing"
        e["n_shown_candidates"] = len(kept or [])
        e["n_excluded_objects"] = len(excl or [])
        e["n_dropped_by_gate"] = det.get("n_dropped")
        e["original_albus_outlines"] = dict(core="available" if os.path.exists(os.path.join(rv, f"{sid}_candidates.nii.gz")) else "missing",
                                            extent="available" if os.path.exists(os.path.join(rv, f"{sid}_candidates_extent.nii.gz")) else "missing",
                                            extent_version=(R.json(os.path.join(rv, f"{sid}_extent.json")) or {}).get("version"))
        # expert calls
        calls = R.csv(os.path.join(rv, f"{sid}_calls_{rname}.csv")) or []
        cc = Counter(c.get("call") for c in calls)
        ids_called = {str(c.get("cand_id")) for c in calls}
        e["n_calls"] = len(calls)
        e["n_accepted_cSS"] = sum(cc[k] for k in POSITIVE)
        e["n_rejected"] = sum(cc[k] for k in NEGATIVE_CALLS)
        e["n_rejected_by_class"] = {k: cc[k] for k in sorted(NEGATIVE_CALLS) if cc[k]}
        e["n_near_ich"] = sum(cc[k] for k in SPECIAL)
        e["n_uncertain"] = sum(cc[k] for k in UNCERTAIN)
        e["n_other_calls"] = sum(v for k, v in cc.items() if k not in POSITIVE | NEGATIVE_CALLS | SPECIAL | UNCERTAIN)
        e["n_unreviewed_candidates"] = len([r for r in (kept or []) if str(r.get("cand_id")) not in ids_called])
        e["accepted_candidates"] = "available" if calls else "missing"
        e["rejected_candidates"] = "available" if calls else "missing"
        e["final_review"] = dict(saved=fin.get("saved"), read_mode=fin.get("read_mode"), read_phase=fin.get("read_phase"),
                                 ai_visible=fin.get("ai_visible"), meter_visible=fin.get("meter_visible"), n_read=fin.get("n_read"),
                                 n_candidates=fin.get("n_candidates"), audit_n_shown=fin.get("audit_n_shown"), audit_n_read=fin.get("audit_n_read"),
                                 n_unreviewed=(fin.get("reviewer_score") or {}).get("n_unreviewed"),
                                 category=(fin.get("reviewer_score") or {}).get("category"),
                                 L_score=(fin.get("reviewer_score") or {}).get("L_score"), R_score=(fin.get("reviewer_score") or {}).get("R_score"))
        # history
        ev = R.lines(os.path.join(rv, f"{sid}_events_{rname}.jsonl")) or []
        log = R.csv(os.path.join(rv, f"{sid}_review_log.csv"))
        hist_dir = os.path.join(rv, "call_history", sid)
        n_hist = len(glob.glob(os.path.join(hist_dir, "*_calls.csv"))) if os.path.isdir(hist_dir) else 0
        e["review_history"] = "available" if (ev and log is not None) else ("incomplete" if ev or log else "missing")
        e["n_events"] = len(ev)
        e["event_kinds"] = dict(Counter(x.get("kind") for x in ev))
        e["n_history_snapshots"] = n_hist
        e["blind_ids_recorded"] = any(x.get("kind") == "blind_ids" for x in ev)
        e["ai_released_during_read"] = any(x.get("ai_released_in_app") for x in ev if isinstance(x, dict))
        # missed marks
        mk = R.csv(os.path.join(rv, f"{sid}_missed_by_{rname}.csv")) or []
        act = [m for m in mk if (m.get("status") or "active") == "active"]
        e["n_missed_marks_active"] = len(act)
        e["n_missed_marks_deleted"] = len(mk) - len(act)
        e["missed_candidate_annotations"] = "available" if mk else "none recorded"
        for m in mk:
            t = m.get("time") or ""
            if (m.get("status") or "active") == "active" and (first_mark is None or t < first_mark):
                first_mark = t
            cls, det_ = classify_fate(m.get("detector_fate"))
            shown_calls = [cc_ for cc_ in calls if str(cc_.get("cand_id")) in set(det_.get("shown", []) if isinstance(det_, dict) else [])]
            sc = {x.get("call") for x in shown_calls}
            if cls == "overlaps_shown_candidate":
                cls = ("extent_beyond_shown_cSS_candidate" if sc == {"cSS"} else
                       "overlaps_shown_candidate_called_not_cSS" if sc and "cSS" not in sc else "overlaps_shown_candidate")
            marks_rows.append(dict(study=sid, patient_key=e["patient_key"], partition=e["partition"], missed_id=m.get("missed_id"),
                                   status=m.get("status") or "active", time=t, plane=m.get("plane"), slice=m.get("slice"), shape=m.get("shape"),
                                   vox_i=m.get("vox_i"), vox_j=m.get("vox_j"), vox_k=m.get("vox_k"), x_mm=m.get("x_mm"), y_mm=m.get("y_mm"), z_mm=m.get("z_mm"),
                                   n_points=len(json.loads(m.get("points") or "[]")[0]) if (m.get("points") or "").startswith("[[") else "",
                                   has_outline="drawn region (rectangle/pen), not a voxel mask" if m.get("points") else "point only",
                                   detector_fate=m.get("detector_fate"), miss_class=cls,
                                   rules=";".join(det_.get("rules", [])) if isinstance(det_, dict) else "",
                                   overlapped_shown=";".join(det_.get("shown", [])) if isinstance(det_, dict) else "",
                                   overlapped_shown_calls=";".join(sorted({x.get("call") for x in shown_calls})),
                                   context=m.get("context"), read_phase=m.get("read_phase"), ai_visible=m.get("ai_visible"),
                                   study_marks_listed_in_lumos_training=",".join(v for v, M in models.items() if sid in M["marks_studies"]) or "no"))
        # corrected outlines
        rj = R.lines(os.path.join(rv, f"{sid}_refmask_by_{rname}.jsonl"))
        rn = os.path.join(rv, f"{sid}_refmask_by_{rname}.nii.gz")
        e["expert_corrected_outlines"] = "available" if rj else "none recorded"
        e["n_corrected_outlines"] = 0
        if rj:
            latest = {}
            for x in rj:
                latest[str(x.get("cand_id"))] = x
            im = R.nifti(rn)
            arr = None
            zooms = None
            if im is not None:
                import numpy as np
                arr = np.asanyarray(im.dataobj)
                zooms = [round(float(z), 3) for z in im.header.get_zooms()[:3]]
            for cid, x in sorted(latest.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0):
                if x.get("cleared"):
                    continue
                e["n_corrected_outlines"] += 1
                n_sl = n_vox = None
                if arr is not None and cid.isdigit():
                    import numpy as np
                    msk = arr == int(cid)
                    n_vox = int(msk.sum())
                    n_sl = int(np.any(msk, axis=(0, 1)).sum()) if n_vox else 0
                call = next((c.get("call") for c in calls if str(c.get("cand_id")) == cid), "")
                ve, vc = x.get("vs_extent") or {}, x.get("vs_core") or {}
                outline_rows.append(dict(study=sid, patient_key=e["patient_key"], partition=e["partition"], cand_id=cid, expert_call=call or "not called",
                                         format="voxel mask (NIfTI, native SWI grid, value = cand_id) + JSONL edit log",
                                         n_saves=sum(1 for y in rj if str(y.get("cand_id")) == cid), start=x.get("start"),
                                         n_vox=n_vox, n_slices=n_sl, voxel_mm=zooms, ref_mm3=x.get("ref_mm3"),
                                         dice_vs_extent=ve.get("dice"), dice_vs_core=vc.get("dice"), hd95_vs_extent_mm=ve.get("hd95_mm"),
                                         extent_version=x.get("extent_version"), read_phase=x.get("read_phase"), ai_visible=x.get("ai_visible"),
                                         designation="expert-corrected AI segmentation (anchored on the ALBUS outline)"))
        # radiologist grade (separate clinical reader; provenance not recorded in the project)
        g = grades.get(sid)
        e["radiologist_grade_available"] = bool(g and str(g.get("R", "")).strip() != "" and str(g.get("L", "")).strip() != "")
        # exposure
        e["datasets"] = {k: sorted(v) for k, v in sorted(ds_use.get(sid, {}).items())}
        in_train = [v for v, dsid in trained.items() if dsid and "train" in ds_use.get(sid, {}).get(dsid, set())]
        in_test = [v for v, dsid in trained.items() if dsid and "test" in ds_use.get(sid, {}).get(dsid, set())]
        e["training_exposure"] = ("trained on by " + ",".join(in_train)) if in_train else ("not in any training set" if ds_use.get(sid) else "unknown (not in any dataset manifest)")
        e["test_evaluation_exposure"] = ("evaluated as locked test by " + ",".join(in_test)) if in_test else "none"
        e["marks_used_in_training"] = [v for v, M in models.items() if sid in M["marks_studies"]]
        e["partition_exposure"] = (f"{e['partition']} (split {split_cur})" if part else "unknown")
        e["e30_or_threshold_exposure"] = "E30 not applied (no model file in this project); E12-E25 fitted on M02-M11 - overlap: see provenance report"
        # independent free-read status
        free = fin.get("read_phase") == "phase_a" or fin.get("read_mode") in ("free_read", "phase_a")
        e["independent_free_read"] = "established" if free else (
            "not established (candidate-assisted validation read; no Phase-A record)" if fin.get("read_mode") else "unknown")
        lost = (fin.get("saved") or "") < MARK_SAVE_FIX
        e["missed_lesion_search"] = ("possibly incomplete: final review saved before the mark-save fix (01e95bc)" if lost and not act
                                     else "marks recorded (candidate-assisted; not a systematic whole-scan search)" if act
                                     else "no marks recorded (absence of marks is NOT absence of missed lesions)")
        exams.append(e)

    # patient grouping
    by_pat = defaultdict(list)
    for e in exams:
        if e["patient_key"]:
            by_pat[e["patient_key"]].append(e["study"])
    for e in exams:
        grp = by_pat.get(e["patient_key"], [])
        e["n_exams_same_patient"] = len(grp)

    # eligibility
    for e in exams:
        el = {}
        reviewed = e["n_unreviewed_candidates"] == 0 and (e["n_calls"] > 0 or e["n_shown_candidates"] == 0)
        dev = e["partition"] == "development"
        hist_test = e["partition"] == "test"
        block = []
        if e["patient_grouping"] != "resolved":
            block.append("patient grouping unresolved")
        if e["qc_status"] in ("insufficient_quality",):
            block.append("QC insufficient")
        el["candidate_classification_development"] = ("eligible" if reviewed and dev and not block else
                                                      "internal validation only (historical test group)" if reviewed and hist_test else
                                                      "not eligible pending clarification: " + "; ".join(block or ["review incomplete" if not reviewed else "partition unknown"]))
        def by_part(has, ok, none):
            if not has:
                return none
            if dev:
                return ok
            if hist_test:
                return "internal validation only (historical test group)"
            return "not eligible pending clarification: partition / patient grouping unresolved"
        el["albus_missed_candidate_development"] = by_part(e["n_missed_marks_active"], "eligible (floor evidence, candidate-assisted marks)", "no marks")
        el["segmentation_training"] = by_part(e["n_corrected_outlines"], "eligible as expert-corrected AI segmentation (anchored; not for validating the extent rule)", "no corrected outlines")
        el["nox_measurement_development"] = (by_part(True, "eligible (corrected outlines + acquisition metadata)", "") if e["n_corrected_outlines"] and e["acquisition"]["voxel_mm"]
                                             else by_part(reviewed and e["n_calls"] > 0, "candidate-level only (no corrected outline)", "not eligible (no expert-labelled candidates)"))
        el["lumos_image_pattern_development"] = by_part(reviewed and e["n_calls"] > 0,
                                                        "eligible once MRI is accessible" if e["mri_source"].startswith("inaccessible") else "eligible",
                                                        "not eligible (no expert-labelled candidates)")
        el["internal_validation"] = "yes (historical test group, consulted 3x)" if hist_test else "available as development-fold validation" if dev else "unknown"
        el["independent_reference_standard_evaluation"] = "not eligible: no independent free read; candidate-assisted single reader"
        if e["marks_used_in_training"] or "trained on" in e["training_exposure"]:
            el["note"] = "already used for model training (" + ", ".join(sorted(set(e["marks_used_in_training"]) | set(e["training_exposure"].replace("trained on by ", "").split(",")) - {""})) + "): never an independent test study"
        e["eligibility"] = el

    # ---- summary
    def cnt(f):
        return sum(1 for e in exams if f(e))
    S = dict(tool=TOOL, base_hint=os.path.basename(B), n_exams=len(exams), n_patients=len(by_pat),
             n_patients_multiple_exams=sum(1 for v in by_pat.values() if len(v) > 1),
             reviewers={rev_alias[k]: v for k, v in reviewers.items()},
             partition=dict(Counter(e["partition"] for e in exams)),
             patients_by_partition=dict(Counter(next(e["partition"] for e in exams if e["patient_key"] == k) for k in by_pat)),
             mri_source=dict(Counter(e["mri_source"] for e in exams)),
             with_candidate_labels=cnt(lambda e: e["n_calls"] > 0), fully_reviewed=cnt(lambda e: e["n_unreviewed_candidates"] == 0), exams_zero_shown_candidates=cnt(lambda e: e["n_shown_candidates"] == 0),
             n_calls=sum(e["n_calls"] for e in exams), n_accepted_cSS=sum(e["n_accepted_cSS"] for e in exams),
             exams_with_accepted_cSS=cnt(lambda e: e["n_accepted_cSS"] > 0), n_rejected=sum(e["n_rejected"] for e in exams),
             rejected_by_class=dict(sum((Counter(e["n_rejected_by_class"]) for e in exams), Counter())),
             n_near_ich=sum(e["n_near_ich"] for e in exams), n_uncertain=sum(e["n_uncertain"] for e in exams),
             n_unreviewed_candidates=sum(e["n_unreviewed_candidates"] for e in exams),
             exams_with_missed_marks=cnt(lambda e: e["n_missed_marks_active"] > 0), n_missed_marks_active=sum(e["n_missed_marks_active"] for e in exams),
             n_missed_marks_deleted=sum(e["n_missed_marks_deleted"] for e in exams),
             patients_with_missed_marks=len({e["patient_key"] for e in exams if e["n_missed_marks_active"]}),
             miss_class=dict(Counter(m["miss_class"] for m in marks_rows if m["status"] == "active")),
             miss_rules=dict(Counter(r for m in marks_rows if m["status"] == "active" for r in m["rules"].split(";") if r)),
             active_marks_in_lumos_listed_studies=sum(1 for m in marks_rows if m["status"] == "active" and m["study_marks_listed_in_lumos_training"] != "no"),
             exams_with_corrected_outlines=cnt(lambda e: e["n_corrected_outlines"] > 0), n_corrected_outlines=len(outline_rows),
             corrected_outline_calls=dict(Counter(o["expert_call"] for o in outline_rows)),
             corrected_outline_start=dict(Counter(o["start"] for o in outline_rows)),
             corrected_outline_multislice=sum(1 for o in outline_rows if (o["n_slices"] or 0) > 1),
             exams_with_extent=cnt(lambda e: e["original_albus_outlines"]["extent"] == "available"),
             read_mode=dict(Counter(e["final_review"]["read_mode"] for e in exams)),
             read_phase=dict(Counter(e["final_review"]["read_phase"] for e in exams)),
             ai_visible=dict(Counter(str(e["final_review"]["ai_visible"]) for e in exams)),
             independent_free_read=dict(Counter(e["independent_free_read"].split(" (")[0] for e in exams)),
             missed_lesion_search=dict(Counter(e["missed_lesion_search"].split(":")[0] for e in exams)),
             radiologist_grade_available=cnt(lambda e: e["radiologist_grade_available"]),
             e30_applied=cnt(lambda e: e["e30_applied"]), v53_active=cnt(lambda e: e["v53_active"]),
             anatomy=dict(Counter(e["anatomy"] for e in exams)), slice_class=dict(Counter(e["acquisition"]["slice_class"] for e in exams)),
             field_T=dict(Counter(str(e["acquisition"]["field_T"]) for e in exams)), sequence=dict(Counter(str(e["acquisition"]["sequence"]) for e in exams)),
             training_exposure=dict(Counter(e["training_exposure"] for e in exams)),
             test_evaluation_exposure=dict(Counter(e["test_evaluation_exposure"] for e in exams)),
             test_consultations=[dict(version=c.get("version"), milestone=c.get("milestone"), n_patients=c.get("n_patients"), digest=c.get("test_digest")) for c in consult],
             eligibility={k: dict(Counter(e["eligibility"][k].split(":")[0].split(" (")[0] for e in exams)) for k in exams[0]["eligibility"] if k != "note"} if exams else {},
             first_saved_mark=first_mark, mark_save_fix=MARK_SAVE_FIX)

    # ---- write (outside the project only)
    fp_before = fingerprint(R.files)
    with open(os.path.join(out, "manifest_full.json"), "w") as f:
        json.dump(exams, f, indent=1, default=str)
    slim_keys = [k for k in exams[0] if k not in ("final_review", "n_rejected_by_class", "event_kinds", "detector_switches")] if exams else []
    slim = []
    for e in exams:
        s = {k: e[k] for k in slim_keys}
        s["final_review"] = {k: e["final_review"][k] for k in ("read_mode", "read_phase", "ai_visible", "meter_visible")}
        slim.append(s)
    with open(os.path.join(out, "manifest_117.json"), "w") as f:
        json.dump(dict(tool=TOOL, note="committed form: study codes + salted patient hashes; no names, no grades", exams=slim), f, indent=1, default=str)
    flat = ["study", "patient_key", "n_exams_same_patient", "partition", "mri_source", "anatomy", "qc_status", "albus_version", "e30_applied", "v53_active",
            "original_albus_candidates", "n_shown_candidates", "n_excluded_objects", "n_calls", "n_accepted_cSS", "n_rejected", "n_near_ich", "n_uncertain",
            "n_unreviewed_candidates", "n_missed_marks_active", "n_corrected_outlines", "review_history", "independent_free_read", "missed_lesion_search",
            "training_exposure", "test_evaluation_exposure", "radiologist_grade_available"]
    with open(os.path.join(out, "manifest_117.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(flat + ["elig_" + k for k in (exams[0]["eligibility"] if exams else {}) if k != "note"])
        for e in exams:
            w.writerow([e.get(k) for k in flat] + [v for k, v in e["eligibility"].items() if k != "note"])
    for name, rows_ in (("missed_marks.csv", marks_rows), ("corrected_outlines.csv", outline_rows)):
        with open(os.path.join(out, name), "w", newline="") as f:
            if rows_:
                w = csv.DictWriter(f, fieldnames=list(rows_[0].keys())); w.writeheader(); w.writerows(rows_)
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(S, f, indent=1, default=str)
    fp_after = fingerprint(R.files)
    changed = [p for p in fp_before if fp_before[p] != fp_after.get(p)]
    with open(os.path.join(out, "fingerprint_check.json"), "w") as f:
        json.dump(dict(files_read=len(fp_before), changed=len(changed), changed_files=[os.path.relpath(p, B) for p in changed]), f, indent=1)
    print(json.dumps(dict(exams=len(exams), files_read=len(fp_before), files_changed=len(changed), out=out), indent=1))
    return 0 if not changed else 2


if __name__ == "__main__":
    sys.exit(main())
