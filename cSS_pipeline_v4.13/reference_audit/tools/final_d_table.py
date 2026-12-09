#!/usr/bin/env python
"""final_d_table.py - FINAL JOB part D (2026-12-09): the table per experiment from a D pass (final_m.py run --pass d) and the acceptance verdict.

usage: final_d_table.py --out ~/PERCIVAL_FINAL/d_out          -> --out/final_d_table.json (+ printed table)

Sets: TUNE = lesions marked by the owner (the 26 marked exams, source "marked"); JUDGE = free-read lesions of exams NOT among the marked
exams (the job: tune on the 26 marked exams, judge on the free-read exams not among them; both reported).
Per experiment arm X against BASE (same exam, same clone inputs):
  (a) lost: lesions shown under BASE and not under X (must be 0); exams where a BASE shown / excluded object is not voxel-identical in X
      (covers every reader-called / protected object, which are BASE objects) - must be 0
  (b) newly shown: lesions not shown under BASE and shown under X, by BASE bucket, lesion and patient level, all / without Study-027
  (c) extra objects per exam: median / p90 / max of all extra, extra within the top 30 and within the top 50
  (d) top 30: patients with a lesion in the top 30 and lesions in the top 30, BASE vs X
Acceptance (job): (a) = 0; (b) >= 2 newly shown lesions in JUDGE; (c) median extra within the top 50 <= 5; (d) not worse (TUNE and JUDGE).
Development data; free-read reference = single reader; not a validation result."""
import argparse
import glob
import json
import os
from collections import Counter, defaultdict

import numpy as np

import sys  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_m import counted_per, METRIC  # noqa: E402


def shown(f):
    return (f or {}).get("cls") == "shown"


def summ(v):
    v = [x for x in v if x is not None]
    return dict(n=len(v), median=float(np.median(v)) if v else None, p90=float(np.percentile(v, 90)) if v else None, max=max(v) if v else None)


def lesion_sets(per):
    marked_exams = {r["study"] for r in per if r.get("marked")}
    tune, judge = [], []
    for r in per:
        for x in r.get("lesions", []):
            if x["source"] == "marked":
                tune.append((r["study"], x))
            elif x["source"] == "free_read" and r["study"] not in marked_exams:
                judge.append((r["study"], x))
    return dict(TUNE=tune, JUDGE=judge)


def arm_table(per, arm):
    sets = lesion_sets(per)
    out = {}
    for sname, L in sets.items():
        for keep_name, keep in (("all", lambda s: True), ("excluding_Study-027", lambda s: s != "Study-027")):
            LL = [(s, x) for s, x in L if keep(s) and arm in x.get("fate", {}) and "BASE" in x.get("fate", {})]
            lost = [(s, x) for s, x in LL if shown(x["fate"]["BASE"]) and not shown(x["fate"][arm])]
            new = [(s, x) for s, x in LL if not shown(x["fate"]["BASE"]) and shown(x["fate"][arm])]
            top = lambda a: [(s, x) for s, x in LL if shown(x["fate"][a]) and (x["fate"][a].get("rank") or 999) <= 30]  # noqa: E731
            tb, ta = top("BASE"), top(arm)
            out[f"{sname}/{keep_name}"] = dict(
                lesions=len(LL), patients=len({s for s, _ in LL}),
                a_lost_lesions=len(lost), a_lost=[dict(study=s, source=x["source"], lesion=x["lesion"]) for s, x in lost],
                b_newly_shown=dict(lesions=len(new), patients=len({s for s, _ in new}), by_bucket=dict(Counter(x["fate"]["BASE"]["bucket"] for _, x in new)),
                                   top30=sum(1 for _, x in new if (x["fate"][arm].get("rank") or 999) <= 30),
                                   top50=sum(1 for _, x in new if (x["fate"][arm].get("rank") or 999) <= 50)),
                d_top30=dict(base_lesions=len(tb), arm_lesions=len(ta), base_patients=len({s for s, _ in tb}), arm_patients=len({s for s, _ in ta})))
    obj = [r["objects"][arm] for r in per if arm in r.get("objects", {}) and "extra" in r["objects"][arm]]
    out["a_add_only"] = dict(exams=len(obj),
                             exams_base_shown_not_identical=sum(1 for o in obj if o.get("base_shown_kept_identical") != o.get("base_shown")),
                             exams_base_excluded_not_identical=sum(1 for o in obj if o.get("base_excluded_kept_identical") != o.get("base_excluded")),
                             exams_base_top30_changed=sum(1 for o in obj if o.get("base_top30_changed")))
    out["c_extra_per_exam"] = {k: summ([o.get(k) for o in obj]) for k in ("extra", "extra_top30", "extra_top50")}
    for keep_name, keep in (("all", lambda s: True), ("excluding_Study-027", lambda s: s != "Study-027")):
        o2 = [r["objects"][arm] for r in per if keep(r["study"]) and arm in r.get("objects", {}) and "extra" in r["objects"][arm]]
        out[f"c_extra_top50/{keep_name}"] = summ([o.get("extra_top50") for o in o2])
    return out


def verdict(t):
    a = (t["TUNE/all"]["a_lost_lesions"] == 0 and t["JUDGE/all"]["a_lost_lesions"] == 0 and t["a_add_only"]["exams_base_shown_not_identical"] == 0
         and t["a_add_only"]["exams_base_excluded_not_identical"] == 0)
    b = t["JUDGE/all"]["b_newly_shown"]["lesions"] >= 2
    med = t["c_extra_per_exam"]["extra_top50"]["median"]
    c = med is not None and med <= 5
    d = all(t[f"{s}/all"]["d_top30"]["arm_patients"] >= t[f"{s}/all"]["d_top30"]["base_patients"]
            and t[f"{s}/all"]["d_top30"]["arm_lesions"] >= t[f"{s}/all"]["d_top30"]["base_lesions"] for s in ("TUNE", "JUDGE"))
    why = [n for n, ok in (("(a) a lesion or object lost", a), ("(b) fewer than 2 newly shown lesions in the judging set", b),
                           ("(c) median extra objects within the top 50 above 5", c), ("(d) top 30 worse", d)) if not ok]
    return dict(a=a, b=b, c=c, d=d, accepted=not why, failed_because=why)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    O = os.path.abspath(os.path.expanduser(a.out))
    per = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(O, "per", "*.json")))]
    per = counted_per([r for r in per if "lesions" in r])           # METRIC: a mark inside a shown candidate's full extent counts as shown
    arms = sorted({k for r in per for x in r.get("lesions", []) for k in x.get("fate", {})} - {"BASE", "MEAS", "ARMB"})
    res = dict(tool="final_d_table/1.1", metric=METRIC, label="development data; TUNE = owner-marked lesions, JUDGE = free-read lesions of exams not marked; single-reader free-read",
               exams=len(per), whole_exam_lost=[r["study"] for r in per if r.get("whole_exam_lost")], experiments={})
    for arm in arms:
        t = arm_table(per, arm); t["verdict"] = verdict(t); res["experiments"][arm] = t
    # D-OUTLINE (metric check, no detector change): BASE lesions whose mark lies in a SHOWN candidate's grown extent but not its core
    oi = [(r["study"], x["fate"]["BASE"]) for r in per for x in r.get("lesions", [])
          if "outline_incomplete" in ((x.get("fate", {}).get("BASE") or {}).get("cls"), (x.get("fate", {}).get("BASE") or {}).get("bucket_before"))]
    res["d_outline"] = dict(lesions=len(oi), patients=len({s for s, _ in oi}),
                            covered_by_a_shown_candidate_extent=sum(1 for _, f in oi if f.get("extent_rank") is not None),
                            extent_rank_top30=sum(1 for _, f in oi if (f.get("extent_rank") or 999) <= 30),
                            extent_rank_top50=sum(1 for _, f in oi if (f.get("extent_rank") or 999) <= 50),
                            without_Study027=sum(1 for s, _ in oi if s != "Study-027"))
    json.dump(res, open(os.path.join(O, "final_d_table.json"), "w"), indent=1)
    for arm, t in res["experiments"].items():
        v = t["verdict"]
        print(f"{arm}: lost {t['TUNE/all']['a_lost_lesions']}+{t['JUDGE/all']['a_lost_lesions']}, new TUNE {t['TUNE/all']['b_newly_shown']['lesions']} "
              f"JUDGE {t['JUDGE/all']['b_newly_shown']['lesions']} (w/o 027 {t['JUDGE/excluding_Study-027']['b_newly_shown']['lesions']}), "
              f"extra top50 median {t['c_extra_per_exam']['extra_top50']['median']} -> {'ACCEPTED' if v['accepted'] else 'not accepted: ' + '; '.join(v['failed_because'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
