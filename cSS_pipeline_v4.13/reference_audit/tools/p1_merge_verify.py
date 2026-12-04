"""p1_merge_verify.py - P1 merge verification on FRESH APFS clones of the marked exams (owner prompt "P1 decisions and merge
preparation"). READ-ONLY on the live project: inputs are cloned into --workdir (outside the project, local disk, not synced);
review/ and work/ of the live project are fingerprinted (size + mtime) before and after EVERY detector run; a change stops the tool.

Per study, on one fresh clone:
  A    production detector (scripts extracted from 0722a2c), production flags CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1
  OFF  branch detector, production flags, every new flag off       -> must be byte-identical to A (lists, label volumes, dropped)
  NEW  branch detector, the app's NEW defaults (app/css_app.py pipe_env({}): CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1,
       CSS_SOFT_RULES_ORDER=1)
Lesion check (lesions = audit/p1_results/lesion_level_v1.json per_lesion; marks from the live review/ *_missed_by_*.csv, read only;
MATCH_RULE of clone_reconcile): a lesion is shown when any of its marks matches any object of the shown list. Nothing lost = every
lesion shown by A is shown by NEW. Object check: every A shown object (its voxel set) is a NEW shown object.
E22 decision data (owner rule: E22 joins the hard set only if (a) = 0 AND (b) >= 1 per exam on average):
  (a) marked lesions shown by NEW whose every matching NEW object has E22 in rule_flags (would be removed by E22-hard)
  (b) NEW shown objects with E22 in rule_flags (would be removed by E22-hard), per exam
Writes only --out (JSON: study codes and counts) and the clones (deleted per study unless --keep-clones). Prints codes and counts."""
import argparse
import csv
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts")); sys.path.insert(0, HERE)
import albus_rules as AR  # noqa: E402,F401
import rule_counterfactual as RC  # noqa: E402
import clone_reconcile as CR  # noqa: E402
import p1_clone_runs as PCR  # noqa: E402

TOOL = "p1_merge_verify/1.0"
BUDGET = 50


def new_defaults():
    src = open(os.path.join(ROOT, "app", "css_app.py")).read()
    ns = {}
    exec(compile(src[src.index("PIPE_ENV_PRODUCTION = dict("):src.index("# ------------------------------------------------------------------ persistence")], "css_app", "exec"), ns)
    e = ns["pipe_env"]({})
    assert ns["pipe_env"]({"pipeline_defaults": "production"}) == dict(PCR.PROD_FLAGS, NOVIEW="1")
    return e


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def objects(lab):
    """{label id: frozenset of flat voxel indices}"""
    if lab is None:
        return {}
    flat = lab.ravel(); idx = np.flatnonzero(flat)
    out = {}
    if len(idx):
        v = flat[idx]; order = np.argsort(v, kind="stable"); v, idx = v[order], idx[order]
        cut = np.flatnonzero(np.diff(v)) + 1
        for ids, grp in zip(np.split(v, cut), np.split(idx, cut)):
            out[int(ids[0])] = frozenset(grp.tolist())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--workdir", required=True); ap.add_argument("--prod-scripts", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--lesions", default=os.path.join(ROOT, "..", "audit", "p1_results", "lesion_level_v1.json"))
    ap.add_argument("--studies", default=""); ap.add_argument("--pensieve", default="")
    ap.add_argument("--python", default=sys.executable); ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--keep-clones", action="store_true")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    W, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.out))
    for d in (W, O):
        if d == B or d.startswith(B + os.sep):
            sys.exit("refusing: work and output folders must be outside the project")
        if any(t in d for t in ("Mobile Documents", "iCloud", "Dropbox", "OneDrive", "Google Drive", "CloudStorage")):
            sys.exit("refusing: synced folder")
    prod_det = os.path.join(os.path.abspath(a.prod_scripts), "detect_css.py")
    if not RC.sha(prod_det).startswith(RC.PINNED_DETECT_PREFIX):
        sys.exit("refusing: --prod-scripts detect_css.py is not the production detector (0722a2c)")
    br_det = os.path.join(ROOT, "scripts", "detect_css.py")
    NEW = new_defaults()
    L = json.load(open(a.lesions))
    les_by = {}
    for x in L["per_lesion"]:
        les_by.setdefault(x["study"], []).append(x)
    ids = a.studies.split(",") if a.studies else sorted(les_by)
    os.makedirs(W, exist_ok=True); os.makedirs(O, exist_ok=True)
    fp0 = PCR.dir_fingerprint(B)
    per, stop = [], False
    for s in ids:
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(W, f"{s}_{int(time.time())}")
        try:
            _, src = CR.clone_inputs(B, s, clone, a.pensieve or None)
        except Exception as e:
            per.append(dict(study=s, status=f"blocked: inputs not available ({str(e)[:120]})")); shutil.rmtree(clone, ignore_errors=True); continue
        rec = dict(study=s, input_source=src, runs={})
        snaps = {}
        for name, det, flags in (("A", prod_det, PCR.PROD_FLAGS), ("OFF", br_det, PCR.PROD_FLAGS), ("NEW", br_det, NEW)):
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(det, s, args, clone, flags, a.python, a.timeout)
            after = PCR.dir_fingerprint(B)
            rr = dict(returncode=rc, seconds=dt, live_unchanged=before == after)
            if before != after:
                rr["status"] = "LIVE FILES CHANGED - STOP"; rec["runs"][name] = rr; stop = True; break
            if rc:
                rr["status"] = "detector failed"; rr["tail"] = err[-200:]; rec["runs"][name] = rr; break
            dest = os.path.join(W, "_snap", s, name)
            rr["sha"] = PCR.snap(clone, s, dest); snaps[name] = dest
            if name == "NEW":
                md = (RC.jread(os.path.join(dest, f"{s}_manifest.json")) or {}).get("detect") or {}
                rr["manifest"] = {k: md.get(k) for k in ("detector_version", "e12_inputs", "soft_rules", "soft_rules_order", "soft_rule_parity_mismatches")}
            rec["runs"][name] = rr
        if set(snaps) == {"A", "OFF", "NEW"}:
            A_, F_ = rec["runs"]["A"]["sha"], rec["runs"]["OFF"]["sha"]
            rec["off_byte_identical_to_A"] = {k: F_[k] == A_[k] for k in PCR.COMPARED}
            swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
            grid = CR.Grid(swi)
            labA = grid.load(os.path.join(snaps["A"], f"{s}_candidates.nii.gz")); labN = grid.load(os.path.join(snaps["NEW"], f"{s}_candidates.nii.gz"))
            oA, oN = objects(labA), objects(labN)
            setsN = set(oN.values())
            rec["objects"] = dict(A_shown=len(oA), NEW_shown=len(oN), A_objects_in_NEW=sum(1 for v in oA.values() if v in setsN))
            rN = {str(r["cand_id"]): r for r in rows(os.path.join(snaps["NEW"], f"{s}_candidates.csv"))}
            e22 = {i for i, r in rN.items() if "E22" in str(r.get("rule_flags") or "").split(";")}
            flagged = {i for i, r in rN.items() if r.get("soft_rule_first")}
            rec["new_list"] = dict(n=len(rN), flagged=len(flagged), below_budget=sum(1 for i in rN if int(i) > BUDGET),
                                   e22_flagged_objects=len(e22), e22_first=sum(1 for i in flagged if rN[i]["soft_rule_first"].startswith("E22@")),
                                   rule_version_shown=sorted({r["rule_version"] for r in rN.values() if not r.get("soft_rule_first")}))
            cA, cN = CR.label_centroids(labA, grid), CR.label_centroids(labN, grid)
            marks = {str(m.get("missed_id")): m for m in RC.study_marks(rv, s)}
            les = []
            for x in les_by.get(s, []):
                mA, mN = set(), set()
                for mid in x["marks"]:
                    m = marks.get(str(mid))
                    if m is None:
                        continue
                    fp = CR.footprint(m, grid.shape)
                    mA |= {str(i) for i in CR.match(fp, labA, grid, centroids=cA)}
                    mN |= {str(i) for i in CR.match(fp, labN, grid, centroids=cN)}
                les.append(dict(lesion=x["lesion"], five_class=x["five_class"], shown_A=bool(mA), shown_NEW=bool(mN),
                                NEW_within_budget=any(int(i) <= BUDGET for i in mN), NEW_only_flagged=bool(mN) and mN <= flagged,
                                NEW_only_e22=bool(mN) and mN <= e22, marks_missing=[m for m in x["marks"] if str(m) not in marks]))
            rec["lesions"] = les
        rec["live_unchanged"] = all(v.get("live_unchanged") for v in rec["runs"].values())
        per.append(rec)
        if not a.keep_clones:
            shutil.rmtree(clone, ignore_errors=True)
        lz = rec.get("lesions") or []
        print(s, "OFF identical:", all((rec.get("off_byte_identical_to_A") or {0: False}).values()),
              "lesions A/NEW/lost:", sum(x["shown_A"] for x in lz), sum(x["shown_NEW"] for x in lz), sum(x["shown_A"] and not x["shown_NEW"] for x in lz), flush=True)
        with open(os.path.join(O, "p1_merge_verify_per_study.json"), "w") as f:
            json.dump(per, f, indent=1)
        if stop:
            break
    done = [r for r in per if "lesions" in r]
    allL = [x for r in done for x in r["lesions"]]
    n = len(done)
    e22a = sum(1 for x in allL if x["NEW_only_e22"])
    e22b = sum(r["new_list"]["e22_flagged_objects"] for r in done)
    e22_hard = e22a == 0 and n and e22b / n >= 1.0
    summ = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), base_is_live_project_read_only=True,
                production_detector_sha256=RC.sha(prod_det)[:16], branch_detector_sha256=RC.sha(br_det)[:16], new_defaults=NEW,
                studies_requested=len(ids), studies_completed=n,
                blocked=[dict(study=r["study"], status=r.get("status")) for r in per if "runs" not in r],
                failed=[dict(study=r["study"], runs={k: v.get("status") for k, v in r["runs"].items() if v.get("status")}) for r in per if "runs" in r and r not in done],
                live_unchanged_every_run=all(r.get("live_unchanged") for r in per if "runs" in r),
                live_fingerprint_unchanged_overall=PCR.dir_fingerprint(B) == fp0,
                flags_off=dict(byte_identical_studies=sum(1 for r in done if all(r["off_byte_identical_to_A"].values())), of=n),
                new_defaults_lesions=dict(lesions=len(allL), shown_production=sum(x["shown_A"] for x in allL), shown_new=sum(x["shown_NEW"] for x in allL),
                                          lost=sum(1 for x in allL if x["shown_A"] and not x["shown_NEW"]),
                                          added=sum(1 for x in allL if x["shown_NEW"] and not x["shown_A"]),
                                          added_within_budget=sum(1 for x in allL if x["shown_NEW"] and not x["shown_A"] and x["NEW_within_budget"]),
                                          added_only_via_flagged=sum(1 for x in allL if x["shown_NEW"] and not x["shown_A"] and x["NEW_only_flagged"]),
                                          by_five_class={c: dict(n=sum(1 for x in allL if x["five_class"] == c), shown_A=sum(1 for x in allL if x["five_class"] == c and x["shown_A"]),
                                                                 shown_NEW=sum(1 for x in allL if x["five_class"] == c and x["shown_NEW"]))
                                                         for c in sorted({x["five_class"] for x in allL})},
                                          marks_missing=sum(len(x["marks_missing"]) for x in allL)),
                new_defaults_objects=dict(production_objects=sum(r["objects"]["A_shown"] for r in done), preserved_identically=sum(r["objects"]["A_objects_in_NEW"] for r in done),
                                          new_list_objects=sum(r["new_list"]["n"] for r in done), flagged=sum(r["new_list"]["flagged"] for r in done),
                                          below_budget=sum(r["new_list"]["below_budget"] for r in done),
                                          soft_rule_parity_mismatches=sum(int((r["runs"]["NEW"].get("manifest") or {}).get("soft_rule_parity_mismatches") or 0) for r in done),
                                          rule_version_shown=sorted({v for r in done for v in r["new_list"]["rule_version_shown"]})),
                e22=dict(a_marked_lesions_removed=e22a, b_objects_removed=e22b, b_per_exam=round(e22b / n, 2) if n else None,
                         e22_first_match_objects=sum(r["new_list"]["e22_first"] for r in done),
                         rule="hard only if (a) == 0 and (b) >= 1 per exam on average", decision="hard" if e22_hard else "soft"),
                match_rule=CR.MATCH_RULE,
                note="marks are incidental candidate-anchored floors by one reader, not a reference standard; development data, no validation claim")
    with open(os.path.join(O, "p1_merge_verify_summary.json"), "w") as f:
        json.dump(summ, f, indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k not in ("match_rule",)}, indent=1))
    return 0 if not stop else 6


if __name__ == "__main__":
    sys.exit(main())
