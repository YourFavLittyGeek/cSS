#!/usr/bin/env python3
"""P2.1 re-score after the soft-E1 scoring-rule change (2026-12-07, owner decision; detect_css.py unchanged).

Per exam, on ONE fresh clone (clone_reconcile.clone_inputs; Pensieve exams from the drive, sha256-verified), the P2.1 detector is run
with the P2.1 new defaults (N21 arm only). Then:
  1. hash check: candidates / excluded / dropped csv+nii, gen, dark (the core outlines) must equal the N21 hashes recorded by p21_verify;
     the albus-extent/1.2 outline is recomputed and its hash recorded;
  2. 0-4 score with every shown object accepted, by three score_css.py versions on the SAME list:
       d631e66 (production rule: every infratentorial == 1 object left out),
       3c02e63 (first P2.1 rule: infra_core == 1 left out),
       working tree (owner rule: infra_core == 1, or infratentorial == 1 and not e1_softened, left out);
  3. which soft-E1 objects count (number per exam; study code only).
The live project is read-only (fingerprint checked around every detector run); clones are deleted after each exam.

usage: p21_rescore.py run --workdir W --verify V --ref-d631e66 S1 --ref-3c02e63 S2 --out O [--studies a,b] [--pensieve P]
       p21_rescore.py summary --out O
"""
import argparse
import glob
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import p1_free_read_analysis as FA  # noqa: E402
from p1_free_read_analysis import CR, PCR, PMV  # noqa: E402
import p1_merge_verify as MV  # noqa: E402
import p21_verify as PV  # noqa: E402

TOOL = "p21_rescore/1.0"
KEYS = ("multifocality_0_4", "n_foci_total", "infratentorial_accepted", "category")


def cmd_run(a):
    B = os.path.abspath(os.path.expanduser(a.base))
    Wd, O, Vd = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.out, a.verify))
    for d in (Wd, O):
        if not FA._outside(B, d):
            sys.exit("refusing: work and output folders must be outside the project and not synced")
    det = os.path.join(ROOT, "scripts", "detect_css.py")
    N21 = PMV.new_defaults()
    if N21.get("CSS_ZONE_WM_MM") != "4" or N21.get("CSS_SOFT_E1_CORE") != "1":
        sys.exit(f"refusing: the app's new defaults are not the P2.1 decisions: {N21}")
    S = dict(d631e66=os.path.abspath(os.path.expanduser(a.ref_d631e66)), c3c02e63=os.path.abspath(os.path.expanduser(a.ref_3c02e63)),
             new=os.path.join(ROOT, "scripts"))
    recs, marked = PV.exam_sets(B)
    ids = a.studies.split(",") if a.studies else sorted((set(recs) | set(marked)) - set(PV.EXCLUDED))
    os.makedirs(os.path.join(O, "per"), exist_ok=True); os.makedirs(Wd, exist_ok=True)
    for s in ids:
        po = os.path.join(O, "per", f"{s}.json")
        if os.path.exists(po) or s in PV.EXCLUDED:
            continue
        ref = (PV.RC.jread(os.path.join(Vd, "per", f"{s}.json")) or {}).get("runs", {}).get("N21", {}).get("sha")
        man = PV.RC.jread(os.path.join(B, "review", f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"rs_{s}_{os.getpid()}_{int(time.time())}")
        rec = dict(study=s)
        try:
            _, src = CR.clone_inputs(B, s, clone, a.pensieve or None)
            rec["source"] = src
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(det, s, args, clone, N21, a.python, a.timeout)
            if PCR.dir_fingerprint(B) != before:
                rec["status"] = "LIVE FILES CHANGED - STOP"; json.dump(rec, open(po, "w"), indent=1); sys.exit(rec["status"])
            if rc:
                rec["status"] = "detector failed"; rec["tail"] = err[-200:]
            else:
                dest = os.path.join(Wd, f"_rs_snap_{s}_{os.getpid()}")
                sh = PCR.snap(clone, s, dest)
                for pat in PV.EXTRA_CMP:
                    p = os.path.join(clone, pat.format(s=s))
                    sh[pat] = PCR.sha(p) if os.path.exists(p) else None
                swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
                FA.PEV.extent_of(clone, s, swi, dest)
                ext = glob.glob(os.path.join(dest, f"{s}_candidates_extent.nii.gz"))
                rec["extent_sha"] = PCR.sha(ext[0]) if ext else None
                cmp = list(PCR.COMPARED) + list(PV.EXTRA_CMP)
                rec["hash_reference"] = bool(ref)
                rec["hash_equal"] = {k: (sh.get(k) == ref.get(k)) for k in cmp} if ref else None
                rec["hash_all_equal"] = bool(ref) and all(rec["hash_equal"].values())
                cand = MV.rows(os.path.join(clone, "review", f"{s}_candidates.csv"))
                shown = [int(r["cand_id"]) for r in cand]
                soft = [r for r in cand if str(r.get("e1_softened")) == "1"]
                rec["shown"] = len(shown); rec["soft_e1"] = len(soft)
                rec["soft_e1_infratentorial_flag_1"] = sum(1 for r in soft if str(r.get("infratentorial")) == "1")
                rec["infra_core_1_listed"] = sum(1 for r in cand if str(r.get("infra_core")) == "1")
                rec["infratentorial_not_softened_listed"] = sum(1 for r in cand if str(r.get("infratentorial")) == "1" and str(r.get("e1_softened")) != "1")
                sc = {}
                for name, d_ in S.items():
                    r_ = PV.run_score(d_, s, clone, shown, f"p21rs{name}", a.python)
                    sc[name] = {k: r_.get(k) for k in KEYS} if "error" not in r_ and "skipped" not in r_ else r_
                rec["score"] = sc
                rec["changes_vs_d631e66"] = any(sc["new"].get(k) != sc["d631e66"].get(k) for k in KEYS)
                rec["changes_vs_3c02e63"] = any(sc["new"].get(k) != sc["c3c02e63"].get(k) for k in KEYS)
                rec["status"] = "ok"; rec["seconds"] = round(dt, 1)
                shutil.rmtree(dest, ignore_errors=True)
        except Exception as e:
            rec["status"] = f"blocked: {str(e)[:160]}"
        finally:
            shutil.rmtree(clone, ignore_errors=True)
        json.dump(rec, open(po, "w"), indent=1)
        print(s, rec.get("status"), flush=True)


def cmd_summary(a):
    O = os.path.abspath(os.path.expanduser(a.out))
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(O, "per", "*.json")))]
    ok = [r for r in R if r.get("status") == "ok"]
    out = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), label="development data; every shown object accepted (scoring check, not a reading)",
               excluded=PV.EXCLUDED, exams=len(R), completed=len(ok),
               not_completed=[dict(study=r["study"], status=r.get("status")) for r in R if r.get("status") != "ok"],
               hash_check=dict(with_reference=sum(1 for r in ok if r.get("hash_reference")),
                               all_files_equal=sum(1 for r in ok if r.get("hash_all_equal")),
                               files=list(PCR.COMPARED) + list(PV.EXTRA_CMP),
                               differing=[r["study"] for r in ok if r.get("hash_reference") and not r.get("hash_all_equal")]),
               score_changes=dict(vs_d631e66_rule=[r["study"] for r in ok if r.get("changes_vs_d631e66")],
                                  vs_3c02e63_rule=[r["study"] for r in ok if r.get("changes_vs_3c02e63")]),
               soft_e1=dict(objects=sum(r["soft_e1"] for r in ok), exams_with=sum(1 for r in ok if r["soft_e1"]),
                            with_infratentorial_flag_1=sum(r["soft_e1_infratentorial_flag_1"] for r in ok),
                            exams_with_flag_1=[r["study"] for r in ok if r["soft_e1_infratentorial_flag_1"]],
                            infra_core_1_listed=sum(r["infra_core_1_listed"] for r in ok),
                            infratentorial_not_softened_listed=sum(r["infratentorial_not_softened_listed"] for r in ok)),
               per_exam={r["study"]: dict(d631e66=(r["score"]["d631e66"].get("multifocality_0_4"), r["score"]["d631e66"].get("n_foci_total")),
                                          new=(r["score"]["new"].get("multifocality_0_4"), r["score"]["new"].get("n_foci_total")),
                                          soft_e1_flag_1=r["soft_e1_infratentorial_flag_1"])
                         for r in ok if r.get("changes_vs_d631e66")},
               note="score tuples are (multifocality 0-4, foci); d631e66 rule leaves every infratentorial == 1 object out; the owner rule "
                    "leaves out infra_core == 1, or infratentorial == 1 and not e1_softened")
    json.dump(out, open(os.path.join(O, "p21_rescore_summary.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--base", default="~/Percival_project"); r.add_argument("--workdir", required=True)
    r.add_argument("--verify", required=True); r.add_argument("--ref-d631e66", required=True); r.add_argument("--ref-3c02e63", required=True)
    r.add_argument("--out", required=True); r.add_argument("--studies", default=""); r.add_argument("--pensieve", default="")
    r.add_argument("--python", default=sys.executable); r.add_argument("--timeout", type=int, default=7200)
    s = sub.add_parser("summary"); s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cmd_run(a) if a.cmd == "run" else cmd_summary(a)


if __name__ == "__main__":
    main()
