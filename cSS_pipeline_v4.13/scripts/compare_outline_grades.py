#!/usr/bin/env python3
"""Stage 3 (2026-11-30): does grading by the FULL EXTENT agree better with the expert's 0-4 grades than grading by the ridge CORE?
usage: compare_outline_grades.py [--expert labels/expert_grades.csv] [--studies P1,P2] [--boot 2000] [--seed 1]
                                 [--out results/outline_grade_comparison] [--include-test]
For every expert-graded study whose candidates are fully read, score_css.py is run twice on the SAME accepted candidates (the reader's
own accept column): --tag outline_core (ridge core, today's rule) and --outline extent --tag outline_extent (refine.py full extent; made
here when missing or stale - derived, deterministic). Only review/ID_score_outline_*.json are written: the reader's ID_score.json,
css_scores.csv and css_mask are never touched, and no label, call or model changes.
Locked-test patients (partition in Percival's latest dataset manifest, or labels/study_meta.csv split 'test') are left out unless --include-test, because choosing a
grading rule on them would spend the test set. Studies whose partition is unknown are included and counted.
Writes <out>_patients.csv (expert, core and extent L / R / total per patient, which outline is closer), <out>_summary.csv (per scale and
outline: agreement, quadratic kappa with patient-bootstrap CI - the compare_grades.py statistics) and <out>_paired.csv (paired patient
bootstrap of the kappa and exact-agreement difference, extent - core). Research software: patient-level grades only."""
import argparse, json, os, subprocess, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "unified_engine"))
import compare_grades as CG                                                # noqa: E402
from css_common import base as _base, cohen_kappa                          # noqa: E402

TAGS = dict(core="outline_core", extent="outline_extent")


def partition(B, sid):
    """'test' / 'development' / None (unknown) - read only, never creates a split"""
    mp = os.path.join(B, "labels", "study_meta.csv")
    if os.path.exists(mp):
        m = pd.read_csv(mp, dtype=str).fillna("")
        r = m[m.get("subject", m.get("study_id", pd.Series(dtype=str))) == sid] if len(m) else m
        if len(r) and "split" in r.columns and r.split.iloc[-1] == "test": return "test"
    try:                                                                  # Percival: the latest dataset manifest records each study's partition
        from uengine.percival import datasets as DS
        st = os.path.join(B, "percival"); L = DS.listing(st)
        if L:
            P_ = {e.get("study"): e.get("partition") for e in (DS.load(st, L[-1]["id"]) or {}).get("examples", [])}
            if P_.get(sid): return P_[sid]
    except Exception: pass
    return None


def ready(B, sid):
    """None when the study can be graded, else the reason it is skipped"""
    cp = os.path.join(B, "review", f"{sid}_candidates.csv")
    if not os.path.exists(cp): return "no candidate list"
    acc = pd.to_numeric(pd.read_csv(cp).get("accept", pd.Series(dtype=float)), errors="coerce")
    if acc.isna().any(): return f"{int(acc.isna().sum())} candidates not read"
    return None


def score(B, sid, outline):
    from uengine.imaging import refine as RF
    if outline == "extent" and not RF.current(B, sid): RF.run(B, sid)
    cmd = [sys.executable, os.path.join(HERE, "score_css.py"), sid, "--tag", TAGS[outline]] + (["--outline", "extent"] if outline == "extent" else [])
    r = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, CSS_BASE=B))
    if r.returncode: return None, (r.stdout + r.stderr).strip().splitlines()[-1][:160] if (r.stdout + r.stderr).strip() else f"exit {r.returncode}"
    return CG.read_json(os.path.join(B, "review", f"{sid}_score_{TAGS[outline]}.json")), None


def paired(D, boot, seed):
    """patient bootstrap of extent - core: quadratic kappa and exact agreement, per scale"""
    rng = np.random.default_rng(seed); out = []
    for name, e, _, cats in CG.SCALES:
        k = name if name == "total" else name[0].upper()
        d = D.dropna(subset=[f"core_{k}", f"extent_{k}"]); y = d[e].astype(int).values
        a, b = d[f"core_{k}"].astype(int).values, d[f"extent_{k}"].astype(int).values
        cnt = dict(patients_changed=int((a != b).sum()), extent_closer=int((np.abs(b - y) < np.abs(a - y)).sum()),
                   core_closer=int((np.abs(a - y) < np.abs(b - y)).sum()))
        if len(d) < 2: out.append(dict(scale=name, n=len(d), **cnt, note="fewer than 2 patients: no kappa / bootstrap")); continue
        dk = cohen_kappa(y, b, cats, "quadratic") - cohen_kappa(y, a, cats, "quadratic"); de = float((b == y).mean() - (a == y).mean())
        bk, be = [], []
        for _ in range(boot):
            i = rng.integers(0, len(d), len(d)); v = cohen_kappa(y[i], b[i], cats, "quadratic") - cohen_kappa(y[i], a[i], cats, "quadratic")
            if np.isfinite(v): bk.append(v)
            be.append(float((b[i] == y[i]).mean() - (a[i] == y[i]).mean()))
        ci = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] if len(v) > 20 else [None, None]
        out.append(dict(scale=name, n=len(d), delta_kappa_quadratic=None if not np.isfinite(dk) else round(float(dk), 3), delta_kappa_ci95=ci(bk),
                        delta_exact_agreement=round(de, 3), delta_exact_ci95=ci(be), **cnt))
    return pd.DataFrame(out)


def run(B, expert_p, studies=None, boot=2000, seed=1, out=None, include_test=False):
    E = CG.load(expert_p, os.path.join(B, "review", ".no_scores.csv"), B)        # the expert grades, parsed and range-checked by compare_grades
    ids = [s for s in E.study_id if not studies or s in studies]
    S = {o: [] for o in TAGS}; skipped = []; parts = {}
    for sid in ids:
        parts[sid] = partition(B, sid)
        if parts[sid] == "test" and not include_test: skipped.append(dict(study_id=sid, reason="locked test patient")); continue
        why = ready(B, sid)
        if why: skipped.append(dict(study_id=sid, reason=why)); continue
        got = {}
        for o in TAGS:
            got[o], err = score(B, sid, o)
            if err: skipped.append(dict(study_id=sid, reason=f"{o}: {err}")); break
        else:
            for o in TAGS: S[o].append(dict(subject=sid, **{k: got[o].get(k) for k in ("L_score", "R_score", "multifocality_0_4", "scoring_method", "n_candidates", "n_unreviewed")}))
    if not S["core"]: return dict(ok=False, error="no expert-graded study could be graded on both outlines", skipped=skipped)
    T = {}
    for o in TAGS:
        sp = os.path.join(B, "review", f".outline_scores_{o}.csv"); pd.DataFrame(S[o]).to_csv(sp, index=False)
        T[o] = CG.load(expert_p, sp, B); os.remove(sp)
        T[o] = T[o][T[o].study_id.isin([r["subject"] for r in S[o]])]
    D = T["core"][["study_id", "expert_L", "expert_R", "expert_total", "flags"]].copy()
    for o in TAGS:
        for k, c in (("L", "pipe_L"), ("R", "pipe_R"), ("total", "pipe_total")): D[f"{o}_{k}"] = T[o][c].values
    D["partition"] = [parts.get(s) or "unknown" for s in D.study_id]
    D["closer"] = np.where(np.abs(D.extent_total - D.expert_total) < np.abs(D.core_total - D.expert_total), "extent",
                           np.where(np.abs(D.core_total - D.expert_total) < np.abs(D.extent_total - D.expert_total), "core", "same"))
    summ = pd.concat([CG.summarise(T[o], boot, seed).assign(outline=o) for o in TAGS], ignore_index=True)
    P = paired(D, boot, seed)
    res = dict(ok=True, n=len(D), skipped=skipped, unknown_partition=int((D.partition == "unknown").sum()), patients=D, summary=summ, paired=P)
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        D.to_csv(f"{out}_patients.csv", index=False); summ.to_csv(f"{out}_summary.csv", index=False); P.to_csv(f"{out}_paired.csv", index=False)
        pd.DataFrame(skipped, columns=["study_id", "reason"]).to_csv(f"{out}_skipped.csv", index=False)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--expert", default=""); ap.add_argument("--studies", default=""); ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--out", default=""); ap.add_argument("--include-test", action="store_true")
    a = ap.parse_args(); B = _base()
    R = run(B, a.expert or f"{B}/labels/expert_grades.csv", [s for s in a.studies.split(",") if s] or None, a.boot, a.seed,
            a.out or f"{B}/results/outline_grade_comparison", a.include_test)
    if not R["ok"]: sys.exit(f"compare_outline_grades: {R['error']} ({len(R['skipped'])} skipped)")
    t = R["paired"].set_index("scale").loc["total"]
    print(f"compare_outline_grades: {R['n']} patients graded on core and extent ({len(R['skipped'])} skipped, {R['unknown_partition']} partition unknown)")
    for o in TAGS:
        r = R["summary"][(R["summary"].outline == o) & (R["summary"].scale == "total")].iloc[0]
        print(f"  {o:6s} total 0-4: exact {r.exact_agreement}  quadratic kappa {r.kappa_quadratic} {r.kappa_quadratic_ci95}")
    print(f"  extent - core: kappa {t.get('delta_kappa_quadratic')} {t.get('delta_kappa_ci95')}, exact {t.get('delta_exact_agreement')} {t.get('delta_exact_ci95')}; "
          f"{t.patients_changed} patients changed, extent closer {t.extent_closer}, core closer {t.core_closer}")
    print(f"  -> {a.out or B + '/results/outline_grade_comparison'}_patients / _summary / _paired / _skipped.csv")
