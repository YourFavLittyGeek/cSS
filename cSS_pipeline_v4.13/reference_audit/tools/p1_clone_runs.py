"""p1_clone_runs.py - P1 WP2 parity (D1 / D5, flags off) + WP3 arm-B cache, on APFS clones of the marked exams.

READ-ONLY on the live project: inputs are cloned into --workdir (outside the project, local disk); review/ and work/ of the
live project are fingerprinted (size + mtime of every file) before and after EVERY detector run; a change stops the tool.

Per study, on one clone of the inputs:
  A    production detector (scripts extracted from 0722a2c, --prod-scripts), production flags CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1
  B    branch detector, production flags, every new flag off                    -> must be byte-identical to A
  D1   branch detector, production flags with CSS_CONF=0 (D1)                    -> E30 fired? (byte comparison with A reported)
  C    branch detector, production flags + CSS_E12_INPUTS=1 (D5)                 -> production columns identical to A, appended
       columns last; rule parity with E12 RECOMPUTED from e12_first_pass_mm3 (never from the reason text)
  ARMB branch detector, CSS_KEEP_ALL=1 CSS_SOFT_GATES=1 + production flags + CSS_E12_INPUTS=1 + CSS_SOFT_RULES=1
       -> lists, label volumes, manifest, qc and work/<ID>_gen.nii.gz copied to --cache (MRI-derived: local disk only)
Compared files: review/<ID>_candidates.csv, _excluded.csv, _candidates.nii.gz, _excluded.nii.gz, work/<ID>_dropped.csv.

Usage: python reference_audit/tools/p1_clone_runs.py --base ~/Percival_project --workdir DIR --prod-scripts DIR --cache DIR --out DIR
       [--studies A,B] [--marked-only] [--python PY]
Prints study codes and counts only."""
import argparse
import csv
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts")); sys.path.insert(0, HERE)
import albus_rules as AR  # noqa: E402
import rule_counterfactual as RC  # noqa: E402
import clone_reconcile as CRC  # noqa: E402  (sha256-verified Pensieve cloning, as in P0)

TOOL = "p1_clone_runs/1.0"
PROD_FLAGS = dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1")
NEW_FLAGS = ("CSS_E12_INPUTS", "CSS_SOFT_RULES", "CSS_SOFT_RULES_ORDER", "CSS_PERCIVAL_D2")
COMPARED = ("review/{s}_candidates.csv", "review/{s}_excluded.csv", "review/{s}_candidates.nii.gz", "review/{s}_excluded.nii.gz",
            "work/{s}_dropped.csv")


def sha(p):
    return RC.sha(p) if os.path.exists(p) else None


def dir_fingerprint(base):
    fp = {}
    for d in ("review", "work"):
        for root, _, files in os.walk(os.path.join(base, d)):
            for f in files:
                p = os.path.join(root, f)
                try:
                    st = os.lstat(p); fp[os.path.relpath(p, base)] = (st.st_size, st.st_mtime)
                except OSError:
                    pass
    return fp


def csv_rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def header(p):
    with open(p, newline="") as f:
        return next(csv.reader(f), [])


def run(det, sid, args, clone, flags, py, timeout):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
    env.update(CSS_BASE=clone, PYTHONWARNINGS="ignore", PYTHONDONTWRITEBYTECODE="1", **flags)
    for k in NEW_FLAGS:
        env.setdefault(k, "")
    t0 = time.time()
    r = subprocess.run(["nice", "-n", "10", py, det] + list(args), env=env, capture_output=True, text=True, timeout=timeout)
    return r.returncode, round(time.time() - t0, 1), (r.stderr or r.stdout)[-300:]


def snap(clone, sid, dest):
    os.makedirs(dest, exist_ok=True); out = {}
    for pat in COMPARED + ("review/{s}_manifest.json", "review/{s}_qc.json"):
        p = os.path.join(clone, pat.format(s=sid))
        if os.path.exists(p):
            q = os.path.join(dest, os.path.basename(p)); shutil.copy2(p, q); out[pat] = sha(q)
        else:
            out[pat] = None
    return out


def e12_recompute(clone, sid):
    """rule parity with E12 recomputed from the recorded first-pass volume; reason text never used"""
    rv = os.path.join(clone, "review")
    ctx = AR.context_from_records(RC.jread(os.path.join(rv, f"{sid}_manifest.json")), RC.jread(os.path.join(rv, f"{sid}_qc.json")))
    res = dict(n=0, ok=0, e12_rows=0, e12_recomputed=0, e12_by_reason_text=0, band_consistent=0, mismatches=[])
    for lst, fn in (("kept", "candidates"), ("excluded", "excluded")):
        for r in csv_rows(os.path.join(rv, f"{sid}_{fn}.csv")):
            v = AR.num(r.get("e12_first_pass_mm3")); band = bool(v > AR.E12_MM3) if AR.fin(v) else None
            res["n"] += 1
            if band is not None and str(int(band)) == str(r.get("e12_band")).split(".")[0]:
                res["band_consistent"] += 1
            if band is None:
                res["mismatches"].append(dict(list=lst, id=r.get("cand_id") or r.get("excl_id"), why="no e12_first_pass_mm3")); continue
            got = AR.first_match(dict(r, _band=str(band)), ctx, unknown="raise")
            rec = r.get("rule_version") or ""
            if rec.startswith("E12@"):
                res["e12_rows"] += 1; res["e12_recomputed"] += 1
            if (AR.rule_version(got) == rec) if got else (rec in AR.READABLE_RULESETS):
                res["ok"] += 1
            else:
                res["mismatches"].append(dict(list=lst, id=r.get("cand_id") or r.get("excl_id"), production=rec, module=AR.rule_version(got)))
    return res


def production_columns_equal(a_csv, c_csv):
    ha, hc = header(a_csv), header(c_csv)
    if hc[:len(ha)] != ha:
        return False, "header prefix differs"
    ra, rc = csv_rows(a_csv), csv_rows(c_csv)
    if len(ra) != len(rc):
        return False, "row count differs"
    for x, y in zip(ra, rc):
        if any(x[k] != y[k] for k in ha):
            return False, "a production value differs"
    return True, f"appended: {hc[len(ha):]}"


def recheck_b(a, B, W, O, br_det):
    """final check after the last detector edit: B (branch, every new flag off) vs the saved production snapshot A"""
    snaps = sorted(d for d in os.listdir(os.path.join(W, "_snap")) if os.path.isdir(os.path.join(W, "_snap", d, "A")))
    if a.studies:
        snaps = [s for s in snaps if s in a.studies.split(",")]
    res = []
    for s in snaps:
        man = RC.jread(os.path.join(B, "review", f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(W, f"{s}_recheck_{int(time.time())}")
        local = os.path.exists(os.path.join(B, "data", f"{s}_swi.nii")) or os.path.exists(os.path.join(B, "data", f"{s}_swi.nii.gz"))
        if local:
            RC.clone_inputs(B, s, clone)
        else:
            CRC.clone_inputs(B, s, clone, a.pensieve or None)
        before = dir_fingerprint(B)
        rc, dt, err = run(br_det, s, args, clone, PROD_FLAGS, a.python, a.timeout)
        after = dir_fingerprint(B)
        A_ = os.path.join(W, "_snap", s, "A")
        same = {pat: (sha(os.path.join(clone, pat.format(s=s))) == sha(os.path.join(A_, os.path.basename(pat.format(s=s))))) for pat in COMPARED}
        res.append(dict(study=s, returncode=rc, live_unchanged=before == after, byte_identical=same))
        shutil.rmtree(clone, ignore_errors=True)
        print(s, "B identical:", all(same.values()), flush=True)
        if before != after:
            break
    summ = dict(tool=TOOL, mode="recheck_b", run_at=time.strftime("%Y-%m-%d %H:%M:%S"), branch_detector_sha256=RC.sha(br_det)[:16],
                studies=len(res), byte_identical=sum(1 for r in res if r["returncode"] == 0 and all(r["byte_identical"].values())),
                live_unchanged_every_run=all(r["live_unchanged"] for r in res), per_study=res)
    with open(os.path.join(O, "p1_recheck_b.json"), "w") as f:
        json.dump(summ, f, indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k != "per_study"}, indent=1))
    return 0 if summ["byte_identical"] == len(res) and summ["live_unchanged_every_run"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--workdir", required=True); ap.add_argument("--prod-scripts", required=True)
    ap.add_argument("--cache", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--studies", default=""); ap.add_argument("--marked-only", action="store_true")
    ap.add_argument("--python", default=sys.executable); ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--keep-clones", action="store_true")
    ap.add_argument("--pensieve", default="", help="Pensieve vault root (/Volumes/Percival/PERCIVAL_VAULT) for exams whose MRI moved there")
    ap.add_argument("--recheck-b", action="store_true", help="re-run only B (final branch detector, flags off) against the saved A snapshots")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    W, C, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.cache, a.out))
    for d in (W, C, O):
        if d == B or d.startswith(B + os.sep):
            sys.exit("refusing: work, cache and output folders must be outside the project")
        if any(t in d for t in ("Mobile Documents", "iCloud", "Dropbox", "OneDrive", "Google Drive", "CloudStorage")):
            sys.exit("refusing: synced folder")
    prod_det = os.path.join(os.path.abspath(a.prod_scripts), "detect_css.py")
    if not RC.sha(prod_det).startswith(RC.PINNED_DETECT_PREFIX):
        sys.exit("refusing: --prod-scripts detect_css.py is not the production detector (0722a2c)")
    br_det = os.path.join(ROOT, "scripts", "detect_css.py")
    if a.recheck_b:
        return recheck_b(a, B, W, O, br_det)
    ids = a.studies.split(",") if a.studies else sorted(os.path.basename(p)[:-len("_manifest.json")] for p in glob.glob(os.path.join(rv, "*_manifest.json")))
    if a.marked_only:
        ids = [s for s in ids if RC.study_marks(rv, s)]
    os.makedirs(W, exist_ok=True); os.makedirs(C, exist_ok=True); os.makedirs(O, exist_ok=True)
    per = []
    stop = False
    for s in ids:
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        local = os.path.exists(os.path.join(B, "data", f"{s}_swi.nii")) or os.path.exists(os.path.join(B, "data", f"{s}_swi.nii.gz"))
        clone = os.path.join(W, f"{s}_{int(time.time())}")
        if local:
            RC.clone_inputs(B, s, clone); src = "project"
        else:
            try:
                _, src = CRC.clone_inputs(B, s, clone, a.pensieve or None)
            except Exception as e:
                per.append(dict(study=s, status=f"blocked: SWI not on this Mac ({str(e)[:120]})")); shutil.rmtree(clone, ignore_errors=True); continue
        rec = dict(study=s, runs={}, input_source=src)
        for name, det, flags in (("A", prod_det, PROD_FLAGS), ("B", br_det, PROD_FLAGS), ("D1", br_det, dict(PROD_FLAGS, CSS_CONF="0")),
                                 ("C", br_det, dict(PROD_FLAGS, CSS_E12_INPUTS="1")),
                                 ("ARMB", br_det, dict(PROD_FLAGS, CSS_KEEP_ALL="1", CSS_SOFT_GATES="1", CSS_E12_INPUTS="1", CSS_SOFT_RULES="1"))):
            before = dir_fingerprint(B)
            rc, dt, err = run(det, s, args, clone, flags, a.python, a.timeout)
            after = dir_fingerprint(B)
            rr = dict(returncode=rc, seconds=dt, live_unchanged=before == after)
            if before != after:
                rr["status"] = "LIVE FILES CHANGED - STOP"; rec["runs"][name] = rr; stop = True; break
            if rc:
                rr["status"] = "detector failed"; rr["tail"] = err[-200:]; rec["runs"][name] = rr; break
            dest = os.path.join(W, "_snap", s, name) if name != "ARMB" else os.path.join(C, s)
            rr["sha"] = snap(clone, s, dest)
            if name == "C":
                rr["e12"] = e12_recompute(clone, s)
                rr["columns"] = {fn: production_columns_equal(os.path.join(W, "_snap", s, "A", f"{s}_{fn}.csv"), os.path.join(clone, "review", f"{s}_{fn}.csv"))
                                 for fn in ("candidates", "excluded")}
                rr["labels_identical"] = all(rr["sha"][k] == rec["runs"]["A"]["sha"][k] for k in COMPARED if k.endswith(".nii.gz"))
            if name == "ARMB":
                g = os.path.join(clone, "work", f"{s}_gen.nii.gz")
                if os.path.exists(g): shutil.copy2(g, os.path.join(C, s, f"{s}_gen.nii.gz"))
                rr["soft_rule_parity_mismatches"] = ((RC.jread(os.path.join(clone, "review", f"{s}_manifest.json")) or {}).get("detect") or {}).get("soft_rule_parity_mismatches")
            if name == "D1":
                rr["e30_rows"] = sum(1 for r in csv_rows(os.path.join(clone, "review", f"{s}_excluded.csv")) if str(r.get("rule_version", "")).startswith("E30"))
            rec["runs"][name] = rr
        A_ = rec["runs"].get("A", {}).get("sha") or {}
        for name in ("B", "D1"):
            x = rec["runs"].get(name, {}).get("sha")
            if x:
                rec[f"{name}_byte_identical_to_A"] = {k: x[k] == A_.get(k) for k in COMPARED}
        live = {k: sha(os.path.join(B, k.format(s=s))) for k in COMPARED[:4]}
        rec["A_equals_live_lists"] = {k: live[k] == A_.get(k) for k in COMPARED[:4]} if A_ else None
        if A_:                                      # the reviewer appends columns (near_ich, reviewed) to the live candidates.csv
            lc = os.path.join(B, "review", f"{s}_candidates.csv"); ac = os.path.join(W, "_snap", s, "A", f"{s}_candidates.csv")
            ha, hl = header(ac), header(lc) if os.path.exists(lc) else []
            ok = bool(hl) and all(c in hl for c in ha) and [{c: r[c] for c in ha} for r in csv_rows(lc)] == csv_rows(ac)
            rec["A_equals_live_candidates_on_detector_columns"] = ok
            rec["live_candidates_extra_columns"] = [c for c in hl if c not in ha]
        per.append(rec)
        if not a.keep_clones:
            shutil.rmtree(clone, ignore_errors=True)
        print(s, "B identical:", all((rec.get("B_byte_identical_to_A") or {0: False}).values()),
              "E12 ok:", (rec["runs"].get("C", {}).get("e12") or {}).get("ok"), "/", (rec["runs"].get("C", {}).get("e12") or {}).get("n"), flush=True)
        with open(os.path.join(O, "p1_clone_runs_per_study.json"), "w") as f:
            json.dump(per, f, indent=1)
        if stop:
            break
    done = [r for r in per if "runs" in r and all(k in r["runs"] and not r["runs"][k].get("status") for k in ("A", "B", "D1", "C", "ARMB"))]
    e12 = [r["runs"]["C"]["e12"] for r in done]
    summ = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), base_is_live_project_read_only=True, studies_requested=len(ids),
                studies_completed=len(done), blocked=[dict(study=r["study"], status=r.get("status")) for r in per if "runs" not in r],
                failed=[dict(study=r["study"], runs={k: v.get("status") for k, v in r["runs"].items() if v.get("status")}) for r in per if "runs" in r and r not in done],
                live_unchanged_every_run=all(v.get("live_unchanged") for r in per if "runs" in r for v in r["runs"].values()),
                flags_off_byte_identical=dict(studies=sum(1 for r in done if all(r["B_byte_identical_to_A"].values())), of=len(done)),
                d1_conf_off=dict(byte_identical_to_A=sum(1 for r in done if all(r["D1_byte_identical_to_A"].values())), of=len(done),
                                 e30_rows=sum(r["runs"]["D1"]["e30_rows"] for r in done)),
                d5=dict(production_columns_identical=sum(1 for r in done if all(v[0] for v in r["runs"]["C"]["columns"].values())), of=len(done),
                        labels_identical=sum(1 for r in done if r["runs"]["C"]["labels_identical"]),
                        rows=sum(x["n"] for x in e12), rows_parity_ok=sum(x["ok"] for x in e12), band_consistent=sum(x["band_consistent"] for x in e12),
                        e12_rows=sum(x["e12_rows"] for x in e12), e12_recomputed=sum(x["e12_recomputed"] for x in e12), e12_by_reason_text=0,
                        mismatches=sum(len(x["mismatches"]) for x in e12)),
                arm_b_cache=dict(path=C, studies=len(done), soft_rule_parity_mismatches=sum(int(r["runs"]["ARMB"].get("soft_rule_parity_mismatches") or 0) for r in done),
                                 note="MRI-derived volumes - local disk only; delete after the P1 results are committed"),
                production_A_equals_live=dict(byte_identical_all_four=sum(1 for r in done if r.get("A_equals_live_lists") and all(r["A_equals_live_lists"].values())),
                                              excluded_and_labels_byte_identical=sum(1 for r in done if r.get("A_equals_live_lists") and all(v for k, v in r["A_equals_live_lists"].items() if "candidates.csv" not in k)),
                                              candidates_equal_on_detector_columns=sum(1 for r in done if r.get("A_equals_live_candidates_on_detector_columns")), of=len(done),
                                              note="the reviewer appends columns to the live candidates.csv; compared on the detector's columns"))
    with open(os.path.join(O, "p1_clone_runs_summary.json"), "w") as f:
        json.dump(summ, f, indent=1)
    print(json.dumps(summ, indent=1))
    return 0 if not stop else 6


if __name__ == "__main__":
    sys.exit(main())
