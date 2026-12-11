"""Stage 1.5 derivations: ARITHMETIC ON COMMITTED OUTPUTS ONLY (no detector run, no model fit, no MRI read).
Usage (from repo root):  python3 research/manuscript_stage1_5/analysis/stage15_derive.py
Writes research/manuscript_stage1_5/analysis/stage15_derived.json and research/manuscript_stage1_5/DEIDENTIFIED_FAILURE_ANALYSIS.csv.
Prints no patient keys. Study codes only."""
import csv, hashlib, json, os, platform, sys
from collections import Counter
R = os.getcwd(); OUT = os.path.join(R, "research/manuscript_stage1_5")
IN = {"fates_p1": "audit/free_read_results/free_read_lesion_fates.json",
      "sens_p1": "audit/free_read_results/free_read_sensitivity.json",
      "follow_p1": "audit/free_read_results/followup_sensitivity.json",
      "base_m": "cSS_pipeline_v4.13/audit/final_results/final_m_summary.json",
      "roc": "cSS_pipeline_v4.13/audit/final_results/final_roc_points.json",
      "l6": "cSS_pipeline_v4.13/audit/final_results/final_l6_pair.json",
      "l6_wo027": "cSS_pipeline_v4.13/audit/final_results/final_l6_pair_without_Study-027.json",
      "manifest": "cSS_pipeline_v4.13/reference_audit/117_review_recovery/manifest_117.csv",
      "marks": "cSS_pipeline_v4.13/reference_audit/117_review_recovery/missed_marks.csv",
      "lesion_v1": "audit/p1_results/lesion_level_v1.json"}
sha = {k: hashlib.sha256(open(os.path.join(R, p), "rb").read()).hexdigest()[:16] for k, p in IN.items()}
J = lambda k: json.load(open(os.path.join(R, IN[k])))
out = dict(tool="stage15_derive/1.0", kind="arithmetic on committed outputs", python=sys.version.split()[0], platform=platform.platform(), inputs=IN, sha256_16=sha)

# ---- P1 (arm b) fates, Study-020 excluded; Study-027 by subtraction
F = J("follow_p1")["runs"]
p1_all = dict(F["all_exams_except_Study-020"]["fates"]["b"], lesions=139)
p1_wo = dict(F["excluding_Study-020_and_Study-027"]["fates"]["b"], lesions=96)
p1_027 = {k: p1_all[k] - p1_wo[k] for k in p1_all}
# ---- BASE fates (final_m), free-read reference
B = J("base_m")["tables"]["BASE"]["free_read"]
def base_fates(t):
    b = t["by_bucket"]; g = lambda k: b.get(k, {}).get("lesions", 0)
    ng = {k.split(":", 1)[1]: v["lesions"] for k, v in b.items() if k.startswith("never_generated")}
    return dict(shown=g("shown_unflagged") + g("shown_flagged"), outline_incomplete=g("outline_incomplete"), removed_by_rule=g("removed_by_rule"),
                removed_by_gate=g("removed_by_gate"), never_generated=sum(ng.values()), lesions=t["lesions"], patients=t["patients"]), ng, \
           {k: v["patients"] for k, v in b.items()}
ba, ba_ng, ba_pat = base_fates(B["all"]); bw, bw_ng, bw_pat = base_fates(B["excluding_Study-027"])
for d in (ba, bw):
    d["other_or_unknown"] = d["lesions"] - sum(d[k] for k in ("shown", "outline_incomplete", "removed_by_rule", "removed_by_gate", "never_generated"))
b027 = {k: ba[k] - bw[k] for k in ba if k != "patients"}
b027_ng = {k: ba_ng.get(k, 0) - bw_ng.get(k, 0) for k in ba_ng}
out["fates"] = dict(P1_all=p1_all, P1_without_027=p1_wo, P1_Study027=p1_027, BASE_all=ba, BASE_without_027=bw, BASE_Study027=b027,
                    BASE_never_generated_stage_all=ba_ng, BASE_never_generated_stage_without_027=bw_ng, BASE_never_generated_stage_Study027=b027_ng,
                    BASE_patients_by_bucket_all=ba_pat, BASE_patients_by_bucket_without_027=bw_pat)
out["unweighted"] = {k: round(v["shown"] / v["lesions"], 4) for k, v in dict(P1_all=p1_all, P1_without_027=p1_wo, P1_Study027=p1_027, BASE_all=ba, BASE_without_027=bw, BASE_Study027=b027).items()}
out["share_not_shown_never_generated"] = {k: round(v["never_generated"] / (v["lesions"] - v["shown"]), 4) for k, v in dict(P1_all=p1_all, P1_without_027=p1_wo, BASE_all=ba, BASE_without_027=bw).items()}

# ---- L6 seed table (spread, not CI)
for k in ("l6", "l6_wo027"):
    L = J(k); rows = {}
    for s in L["seeds"]:
        for m in ("NOX", "NOX+LUMOS", "ALBUS+NOX", "ALBUS+NOX+LUMOS"): rows.setdefault(m, []).append(round(s[m]["auc"], 4))
        for d in ("NOX+LUMOS_minus_NOX", "ALBUS+NOX+LUMOS_minus_ALBUS+NOX"): rows.setdefault(d, []).append(dict(delta=round(s[d]["auc_delta"], 4), ci95=[round(x, 4) for x in s[d]["ci95"]]))
    out[k + "_per_seed"] = rows
    out[k + "_ALBUS+NOX_below_NOX_seeds"] = sum(a < b for a, b in zip(rows["ALBUS+NOX"], rows["NOX"]))

# ---- manifest aggregates (patient keys counted, never printed)
M = list(csv.DictReader(open(os.path.join(R, IN["manifest"]))))
keyed = [r for r in M if r["patient_key"].strip()]; kc = Counter(r["patient_key"] for r in keyed)
i = lambda r, k: int(r[k] or 0)
out["manifest"] = dict(exams=len(M), keyed_exams=len(keyed), distinct_keys=len(kc), keys_with_gt1_exam=sum(v > 1 for v in kc.values()),
                       blank_key_exams=sorted(r["study"] for r in M if not r["patient_key"].strip()),
                       partition=dict(Counter(r["partition"] for r in M)),
                       keys_spanning_partitions=sum(1 for k in kc if len({r["partition"] for r in keyed if r["patient_key"] == k}) > 1),
                       candidates_all=sum(i(r, "n_shown_candidates") for r in M), candidates_Study020=sum(i(r, "n_shown_candidates") for r in M if r["study"] == "Study-020"),
                       unreviewed_all=sum(i(r, "n_unreviewed_candidates") for r in M), accepted_cSS_all=sum(i(r, "n_accepted_cSS") for r in M),
                       accepted_cSS_Study020=sum(i(r, "n_accepted_cSS") for r in M if r["study"] == "Study-020"),
                       exams_with_cSS_call_excl020=sum(1 for r in M if r["study"] != "Study-020" and i(r, "n_accepted_cSS") > 0),
                       blank_key_exams_candidates=sum(i(r, "n_shown_candidates") for r in M if not r["patient_key"].strip()),
                       blank_key_exams_cSS_calls=sum(i(r, "n_accepted_cSS") for r in M if not r["patient_key"].strip()),
                       blank_key_exams_active_marks=sum(i(r, "n_missed_marks_active") for r in M if not r["patient_key"].strip()),
                       Study020_keyed=any(r["study"] == "Study-020" and r["patient_key"].strip() for r in M))
MK = list(csv.DictReader(open(os.path.join(R, IN["marks"]))))
LV = J("lesion_v1")
out["marks"] = dict(rows=len(MK), status=dict(Counter(r["status"] for r in MK)), exams=len({r["study"] for r in MK}),
                    lesion_v1_marks=LV["n_marks"], lesion_v1_lesions=LV["n_lesions"], lesion_v1_five_class=LV["five_class"])
json.dump(out, open(os.path.join(OUT, "analysis/stage15_derived.json"), "w"), indent=1)

# ---- aggregate (NOT per-exam) failure CSV
cols = ["configuration", "subset", "unit", "reference_lesions", "shown", "never_generated", "outline_incomplete", "removed_by_gate", "removed_by_rule", "other_or_unknown", "source"]
src_p1 = IN["follow_p1"] + " (arm b); Study-027 row = all minus without-027"
src_b = IN["base_m"] + " tables.BASE.free_read; Study-027 row = all minus without-027"
rows = []
for cfg, sub, d, src in (("P1", "all (Study-020 excluded)", p1_all, src_p1), ("P1", "without Study-027", p1_wo, src_p1), ("P1", "Study-027 only", p1_027, src_p1),
                         ("BASE", "all (Study-020 excluded)", ba, src_b), ("BASE", "without Study-027", bw, src_b), ("BASE", "Study-027 only", b027, src_b)):
    oth = d["lesions"] - sum(d[k] for k in ("shown", "never_generated", "outline_incomplete", "removed_by_gate", "removed_by_rule"))
    rows.append([cfg, sub, "R2 lesion (aggregate, not per exam)", d["lesions"], d["shown"], d["never_generated"], d["outline_incomplete"], d["removed_by_gate"], d["removed_by_rule"], oth, src])
with open(os.path.join(OUT, "DEIDENTIFIED_FAILURE_ANALYSIS.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(cols); w.writerows(rows)
print(json.dumps({k: out[k] for k in ("fates", "unweighted", "share_not_shown_never_generated")}, indent=1))
print(json.dumps(out["manifest"], indent=1)); print(json.dumps(out["marks"])); print(out["l6_per_seed"]); print("ALBUS+NOX<NOX seeds", out["l6_ALBUS+NOX_below_NOX_seeds"], out["l6_wo027_ALBUS+NOX_below_NOX_seeds"]); print(sha)
