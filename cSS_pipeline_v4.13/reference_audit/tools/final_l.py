"""final_l.py - FINAL JOB part L1 (LUMOS diagnosis) + L6 (NOX + LUMOS vs NOX alone) + T8 (acquisition shortcut) on a CLONE of the project.
EVALUATION ONLY: no model is saved, registered or activated; nothing is written to the live project (read-only, fingerprinted).

Data: the development exams' EXISTING candidate lists with the reader's own calls (the app's ground-truth rules, percival_gui.gather on the
clone) - no re-detection, so every label belongs to the candidate it was given on. Study-020 excluded; lockbox exams refused by the app's
own gate (none are sealed today). Patients = the identity registry's patient ids (the app's grouping).

  prepare  APFS clone of the project into --work/project (p22_v1.cmd_prepare: review, data, work, synthseg, percival, uscore + registry,
           settings, learning authorisation; never the vault, never patients.json).
  gather   per exam on the clone: labelled rows and unread candidates (percival_gui.gather), the app's mark examples (drawn-mark patches and
           ALBUS re-detected confirmed objects), and the lumos-depth1 maps of every candidate (uengine.imaging.patches + lumos_depth, scan
           cortical MAD from the SWI + labels) -> --work/state/l_rows.npz (MRI-derived: local only, deleted after the results are committed).
  diag     L1: per LUMOS variant (swi2 pixel-logistic as trained before this job / with the L3 selection fix / swi2 CNN ensemble / depth1 CNN
           ensemble): 5-fold patient-grouped out-of-fold logits -> spread, per-fold AUC, chosen penalty + grid-edge flag, pooled AUC;
           valid-patch share by slice thickness; positives from candidates vs marks; image origin AUC of the marks (P2.2 rule); over-fit test
           (small training set scored on itself); shuffled labels (patient-level permutation); one-number baselines (patch min of the swi2
           map; depth1 min z vs local cortex); T8 acquisition shortcut.
  pair     L6: the SAME patients and folds, 5 fold seeds: NOX alone vs NOX + LUMOS (depth1) and ALBUS + NOX vs ALBUS + NOX + LUMOS; component
           out-of-fold logits, combiner cross-fitted on the out-of-fold table with the same folds (the app's discover() scheme); AUC with a
           paired patient bootstrap of the difference, top-30 cSS patients per exam over ALL candidates (unread candidates scored by the fold
           model of their patient). Re-admission rule (written before the run): NOX + LUMOS re-admitted only if the AUC difference's lower 95 %
           bound is > 0 AND top-30 cSS patients are not fewer, averaged over the 5 seeds; otherwise LUMOS stays off.
--out gets study codes, counts and numbers only. Development data, single reader; not a validation result."""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
import p22_v1 as V1  # noqa: E402

TOOL = "final_l/1.0"
CLAIM = "development data, single expert reader, patient-grouped cross-validation on clones; evaluation only, no model registered"
SEEDS = (0, 1, 2, 3, 4)


def jl(p, d=None): return V1.jl(p, d)
def js(p, o): return V1.js(p, o)


# ------------------------------------------------------------------ gather
def cmd_gather(a):
    import nibabel as nib
    T = os.path.join(a.work, "project"); PG = V1.init_pg(T)
    from uengine.imaging import patches as PT
    from uengine.percival import lumos_depth as LD
    labelled, unread, marks, cmarks, per = [], [], [], [], {}
    depth = {}
    for s in V1.exams(T):
        pat = PG.IDS().patient(s)
        if not pat: per[s] = dict(status="no patient id"); continue
        if PG.lockbox_blocked(s): per[s] = dict(status="lockbox: refused"); continue
        g = PG.gather(s, labelled=False); L, _ = PG._labels(s)
        G = {r["cand_id"]: r for r in g}
        for r in g:
            (labelled if r["cand_id"] in L else unread).append(dict(r, y=(float(L[r["cand_id"]]) if r["cand_id"] in L else None),
                                                                   maps=None, maps_ext=None, swi2=r.get("maps")))
        try:
            E = PG._examples(s, dict(excluded=False, duplicate=False), rows=G)
            mk = PG._lumos_marks(s, E); cr = PG.confirmed_mark_rows(s, E)
            marks += [dict(study=s, patient=str(pat), cand_id=str(m.get("cand_id")), y=float(m.get("y", 1)), swi2=m.get("maps"), source="drawn mark") for m in mk if m.get("maps") is not None]
            cmarks += [dict(study=s, patient=str(pat), cand_id=str(m.get("cand_id")), y=1.0, swi2=m.get("maps"), source="ALBUS re-detected confirmed") for m in cr if m.get("maps") is not None]
        except Exception as e:
            per.setdefault(s, {})["marks_error"] = f"{type(e).__name__}: {str(e)[:100]}"
        # lumos-depth1 maps of every candidate (same extractor and frame as the app's patches)
        try:
            ch = os.path.join(T, "data", f"{s}_swi.nii"); sg = os.path.join(T, "work", f"{s}_seg_swispace.nii.gz")
            sc = LD.scan_scale(np.asanyarray(nib.load(ch).dataobj), np.asanyarray(nib.load(sg).dataobj)) if os.path.exists(sg) else None
            E2 = PT.extract_study(T, s); nd = 0
            for k, arr in (E2.get("patches") or {}).items():
                if k[0] != "candidates": continue
                M, info = LD.depth_maps(arr, sc)
                if M is not None: depth[(s, int(k[1]))] = M.astype(np.float16); nd += 1
            per.setdefault(s, {}).update(depth_maps=nd, scale=("scan" if sc else "patch"))
        except Exception as e:
            per.setdefault(s, {})["depth_error"] = f"{type(e).__name__}: {str(e)[:100]}"
        per.setdefault(s, {}).update(status=per.get(s, {}).get("status", "ok"), labelled=sum(1 for c in G if c in L), css=int(sum(L.values())), candidates=len(g))
        print(s, per[s].get("labelled"), "labelled", per[s].get("depth_maps"), "depth", flush=True)
    for r in labelled + unread:
        r["depth"] = depth.get((r["study"], int(r["cand_id"])))
    import pickle
    os.makedirs(os.path.join(a.work, "state"), exist_ok=True)
    with open(os.path.join(a.work, "state", "l_rows.pkl"), "wb") as f:
        pickle.dump(dict(labelled=labelled, unread=unread, marks=marks, cmarks=cmarks, per=per), f)
    js(os.path.join(a.work, "state", "l_gather.json"), dict(tool=TOOL, at=time.strftime("%Y-%m-%d %H:%M:%S"), per=per, labelled=len(labelled), unread=len(unread),
                                                         marks=len(marks), confirmed_marks=len(cmarks)))
    print(f"gathered: {len(labelled)} labelled, {len(unread)} unread, {len(marks)} drawn marks, {len(cmarks)} confirmed re-detections")
    return 0


def load(a):
    import pickle
    with open(os.path.join(a.work, "state", "l_rows.pkl"), "rb") as f: D = pickle.load(f)
    ex = {x for x in (getattr(a, "exclude", "") or "").split(",") if x}
    if ex:                                                  # e.g. --exclude Study-027: every number also without the dominant exam
        for k in ("labelled", "unread", "marks", "cmarks"):
            D[k] = [r for r in D[k] if str(r.get("study")) not in ex]
    return D


# ------------------------------------------------------------------ L1 diagnosis
class PixelOld:
    """PixelLogistic exactly as trained before this job (class_weight balanced in the fit, penalty by UNWEIGHTED inner log loss on logspace(0, 4))"""
    def __init__(self, seed=0): self.seed = seed
    def fit(self, M, y, g):
        from uengine.percival import learners as LR
        M = np.asarray(M, np.float32); M = M.copy(); M[:, 2] = 0; Mf = M[:, :, ::-1, :]
        X = np.r_[LR.pool_maps(M), LR.pool_maps(Mf)]; yy = np.r_[y, y]; gg = np.r_[np.asarray(g).astype(str), np.asarray(g).astype(str)]
        self.m = LR.PenalizedLogistic(LR.POOL_COLS, class_weight="balanced"); self.m.fit_nested(X, yy, gg, lambdas=np.logspace(0, 4, 7))
        self.selection = self.m.selection_log[-1]; return self
    def logit(self, M):
        from uengine.percival import learners as LR
        M = np.asarray(M, np.float32).copy(); M[:, 2] = 0; return self.m.logit(LR.pool_maps(M))


def variants(epochs):
    from uengine.percival import learners as LR, cnn as CNN
    return {"swi2_pixel_before": lambda s: PixelOld(s), "swi2_pixel_fixed": lambda s: LR.PixelLogistic(s, use_footprint=False),
            "swi2_cnn_ensemble": lambda s: CNN.SeedEnsemble(s, use_footprint=False), "depth1_cnn_ensemble": lambda s: CNN.DepthEnsemble(s)}


def _fit(model, X, y, g, epochs):
    try: return model.fit(X, y, g, epochs=epochs)
    except TypeError: return model.fit(X, y, g)


def _auc(y, s):
    from uengine.percival.meta import auc
    m = np.isfinite(s); return None if m.sum() < 5 or len(np.unique(y[m])) < 2 else float(auc(y[m], s[m]))


def oof(make, X, y, g, F, epochs, seed=0):
    out = np.full(len(y), np.nan); sel = []
    for i, (tr, te) in enumerate(F):
        if len(np.unique(y[tr])) < 2: continue
        m = _fit(make(seed + i), X[tr], y[tr], g[tr], epochs)
        out[te] = m.logit(X[te]); sel.append(getattr(m, "selection", None))
    return out, sel


def cmd_diag(a):
    from uengine.percival import meta as MT
    D = load(a); L = D["labelled"]; t0 = time.time()
    y_all = np.array([r["y"] for r in L], float); g_all = np.array([str(r["patient"]) for r in L])
    out = dict(tool=TOOL, claim=CLAIM, labelled=len(L), patients=len(set(g_all)), css=int(y_all.sum()))
    # valid-patch share by slice thickness
    sl = np.array([(r.get("char") or {}).get("acq_slice_mm") for r in L], dtype=object)
    def bucket(v):
        try: v = float(v)
        except (TypeError, ValueError): return "unknown"
        return "<=1.5" if v <= 1.5 else ("<=2.5" if v <= 2.5 else ("<=3.0" if v <= 3.0 else ">3.0"))
    B = np.array([bucket(v) for v in sl])
    out["valid_patch_share_by_slice_mm"] = {b: dict(candidates=int((B == b).sum()), swi2=round(float(np.mean([L[i]["swi2"] is not None for i in np.where(B == b)[0]])), 3) if (B == b).any() else None,
                                                 depth1=round(float(np.mean([L[i]["depth"] is not None for i in np.where(B == b)[0]])), 3) if (B == b).any() else None)
                                            for b in ("<=1.5", "<=2.5", "<=3.0", ">3.0", "unknown")}
    out["positives"] = dict(candidates_with_swi2_patch=int(sum(1 for r in L if r["y"] == 1 and r["swi2"] is not None)),
                            drawn_marks_with_patch=int(sum(1 for m in D["marks"] if m["y"] == 1)), confirmed_redetections_with_patch=len(D["cmarks"]))
    # origin AUC of the marks (P2.2 rule) - drawn marks and ALBUS re-detected confirmed objects
    hp = [i for i, r in enumerate(L) if r["y"] == 1 and r["swi2"] is not None]
    Mp = np.stack([L[i]["swi2"] for i in hp]) if hp else None; gp = [str(L[i]["patient"]) for i in hp]
    for key, src in (("drawn", [m for m in D["marks"] if m["y"] == 1]), ("confirmed", D["cmarks"])):
        if src and Mp is not None:
            out[f"origin_auc_{key}"] = MT.image_origin_auc(Mp, np.stack([m["swi2"] for m in src]), gp, [m["patient"] for m in src], 0)
    out["origin_rule"] = f"marks used by LUMOS only if origin AUC <= {MT.ORIGIN_AUC_MAX}"
    # variants
    res = {}
    for name, make in variants(a.epochs).items():
        key = "depth" if name.startswith("depth") else "swi2"
        idx = np.array([i for i, r in enumerate(L) if r[key] is not None]); X = np.stack([np.asarray(L[i][key], np.float32) for i in idx])
        y, g = y_all[idx], g_all[idx]; F = MT.folds(g, 5, 0, y); FID = MT.V.fold_ids(len(y), F)
        o, sel = oof(make, X, y, g, F, a.epochs)
        fin = np.isfinite(o)
        r = dict(n=int(len(idx)), css=int(y.sum()), auc=_auc(y, o), fold_auc=MT.V.fold_auc(y[fin], o[fin], FID[fin]) if fin.sum() >= 5 else None,
                 logit_sd=round(float(np.nanstd(o)), 4), logit_iqr=[round(float(np.nanpercentile(o, 25)), 4), round(float(np.nanpercentile(o, 75)), 4)],
                 distinct_values=int(len(np.unique(np.round(o[fin], 5)))), constant_output=bool(np.nanstd(o) < 1e-3),
                 penalty=[None if s_ is None else dict(chosen=float(s_.get("chosen")) if s_.get("chosen") is not None else None, at_grid_edge=s_.get("at_grid_edge")) for s_ in sel])
        # over-fit test: 12 patients, trained and scored on the same rows (it must be able to learn at all)
        r0 = np.random.default_rng(0); pk = r0.choice(np.unique(g), min(12, len(np.unique(g))), replace=False); sm = np.isin(g, pk)
        if len(np.unique(y[sm])) == 2:
            m = _fit(make(0), X[sm], y[sm], g[sm], max(a.epochs, 40)); r["overfit_train_auc"] = _auc(y[sm], m.logit(X[sm]))
        # shuffled labels: permute cSS status between patients (keeps the within-patient structure) -> must fall to ~0.5
        up = np.unique(g); perm = dict(zip(up, r0.permutation(up))); ys = np.array([y[g == perm[q]].mean() > 0 for q in g], float)
        ys = np.where(ys > 0, y[np.argsort(r0.random(len(y)))], 0.0) if ys.sum() else ys
        if len(np.unique(ys)) == 2:
            os_, _ = oof(make, X, ys, g, MT.folds(g, 5, 1, ys), a.epochs); r["shuffled_labels_auc"] = _auc(ys, os_)
        # one-number baselines
        if key == "swi2":
            r["baseline_patch_min"] = _auc(y, -X[:, 0, 18:31, 8:17].min(axis=(1, 2)))
        else:
            r["baseline_min_z_vs_cortex"] = _auc(y, -X[:, 0, 18:31, :].min(axis=(1, 2)))
        res[name] = r; print(name, json.dumps({k: v for k, v in r.items() if k != "penalty"}), f"{time.time() - t0:.0f}s", flush=True)
    out["variants"] = res
    out["nox_alone_auc_same_rows"] = None
    try:
        CC = list(MT.CHAR_NEW); X = MT.X_of(L, CC, "char"); F = MT.folds(g_all, 5, 0, y_all)
        from uengine.percival import learners as LR
        nz = np.full(len(L), np.nan)
        for tr, te in F:
            m = LR.fit_tabular("logistic", X[tr], y_all[tr], g_all[tr], MT.training_weights([L[i] for i in tr]), CC, 0)
            if m is not None: nz[te] = m.logit(X[te])
        out["nox_alone_auc_same_rows"] = _auc(y_all, nz)
    except Exception as e: out["nox_error"] = f"{type(e).__name__}: {e}"
    out["acquisition_shortcut"] = MT.acquisition_shortcut(L)
    out["seconds"] = round(time.time() - t0)
    js(os.path.join(a.out, "final_l1_diagnosis" + (("_without_" + a.exclude.replace(",", "_")) if a.exclude else "") + ".json"), dict(out, excluded=a.exclude or None))
    return 0


# ------------------------------------------------------------------ L6 paired comparison
def cmd_pair(a):
    from uengine.percival import meta as MT, learners as LR, cnn as CNN
    from uengine.ml_component import MathRecalibration
    D = load(a); L = D["labelled"]; U = D["unread"]; t0 = time.time()
    from collections import Counter as _C
    MISSED = dict(_C(str(m["study"]) for m in D["marks"] if m["y"] == 1))     # review R3: drawn missed cSS count in the top-30 denominator
    y = np.array([r["y"] for r in L], float); g = np.array([str(r["patient"]) for r in L]); w = MT.training_weights(L)
    CC = list(MT.CHAR_NEW); XL = MT.X_of(L, CC, "char"); XU = MT.X_of(U, CC, "char") if U else np.zeros((0, len(CC)))
    mL = np.array([MT._num(r.get("math")) for r in L]); mU = np.array([MT._num(r.get("math")) for r in U])
    dL = np.array([r["depth"] is not None for r in L]); dU = np.array([r["depth"] is not None for r in U]) if U else np.zeros(0, bool)
    gU = np.array([str(r["patient"]) for r in U])
    configs = {"NOX": ["char"], "NOX+LUMOS": ["char", "image"], "ALBUS+NOX": ["math", "char"], "ALBUS+NOX+LUMOS": ["math", "char", "image"]}
    per_seed = []
    for sd in SEEDS[:a.seeds]:
        F = MT.folds(g, 5, 100 + sd, y); FID = MT.V.fold_ids(len(y), F)
        Z = {c: np.full(len(L), np.nan) for c in ("math", "char", "image")}; ZU = {c: np.full(len(U), np.nan) for c in Z}
        for i, (tr, te) in enumerate(F):
            if len(np.unique(y[tr])) < 2: continue
            teU = np.where(np.isin(gU, np.unique(g[te])))[0]
            mr = MathRecalibration().fit(np.nan_to_num(mL[tr]), y[tr], w[tr]); Z["math"][te] = mr.logit(np.nan_to_num(mL[te])) if hasattr(mr, "logit") else np.nan
            if len(teU): ZU["math"][teU] = mr.logit(np.nan_to_num(mU[teU]))
            nm = LR.fit_tabular("logistic", XL[tr], y[tr], g[tr], w[tr], CC, sd)
            Z["char"][te] = nm.logit(XL[te]);
            if len(teU): ZU["char"][teU] = nm.logit(XU[teU])
            trd = tr[dL[tr]]
            if len(trd) >= 20 and len(np.unique(y[trd])) == 2:
                net = CNN.DepthEnsemble(sd + 31 * i).fit(np.stack([np.asarray(L[j]["depth"], np.float32) for j in trd]), y[trd], g[trd], epochs=a.epochs)
                ted = te[dL[te]]
                if len(ted): Z["image"][ted] = net.logit(np.stack([np.asarray(L[j]["depth"], np.float32) for j in ted]))
                tud = teU[dU[teU]] if len(teU) else []
                if len(tud): ZU["image"][tud] = net.logit(np.stack([np.asarray(U[j]["depth"], np.float32) for j in tud]))
            print(f"seed {sd} fold {i + 1}/5 {time.time() - t0:.0f}s", flush=True)
        # combiner cross-fitted on the out-of-fold table (same folds; the app's discover scheme)
        from uengine.percival.nested import SubsetStack
        res = {}
        for name, cols in configs.items():
            sL = np.full(len(L), np.nan); sU = np.full(len(U), np.nan)
            for i, (tr, te) in enumerate(F):
                if len(cols) == 1: sL[te] = Z[cols[0]][te]; teU = np.where(np.isin(gU, np.unique(g[te])))[0]; sU[teU] = ZU[cols[0]][teU]; continue
                st = SubsetStack(cols).fit({c: v[tr] for c, v in Z.items()}, y[tr], g[tr], w[tr])
                sL[te] = st.logit({c: v[te] for c, v in Z.items()})
                teU = np.where(np.isin(gU, np.unique(g[te])))[0]
                if len(teU): sU[teU] = st.logit({c: v[teU] for c, v in ZU.items()})
            ex = MT.exams_for_top30(L, sL, U, sU, missed=MISSED)
            t30 = MT.top30_all(ex, ("model", "albus"))
            res[name] = dict(auc=_auc(y, sL), fold_auc=MT.V.fold_auc(y[np.isfinite(sL)], sL[np.isfinite(sL)], FID[np.isfinite(sL)]),
                             top30_css_patients=t30["model"]["css_patients_found"], css_patients=t30["model"]["css_patients"],
                             top30_css_lesions=t30["model"]["css_lesions_in_top"], css_lesions=t30["model"]["css_lesions"],
                             albus_top30_css_patients=t30["albus"]["css_patients_found"], unread_in_top30=t30["model"]["unread_in_top"],
                             lost_vs_albus=t30.get("model_loses_vs_albus"), _s=sL)
        # paired bootstrap of the AUC difference (patients resampled)
        for a_, b_ in (("NOX", "NOX+LUMOS"), ("ALBUS+NOX", "ALBUS+NOX+LUMOS")):
            sa, sb = res[a_]["_s"], res[b_]["_s"]; m = np.isfinite(sa) & np.isfinite(sb)
            r0 = np.random.default_rng(sd); up = np.unique(g[m]); gi = {q: np.where((g == q) & m)[0] for q in up}; ds = []
            for _ in range(a.boot):
                ix = np.concatenate([gi[q] for q in r0.choice(up, len(up))])
                if len(np.unique(y[ix])) == 2: ds.append(MT.auc(y[ix], sb[ix]) - MT.auc(y[ix], sa[ix]))
            res[f"{b_}_minus_{a_}"] = dict(auc_delta=(_auc(y[m], sb[m]) or 0) - (_auc(y[m], sa[m]) or 0), ci95=[float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))] if ds else None,
                                           top30_patients_delta=res[b_]["top30_css_patients"] - res[a_]["top30_css_patients"])
        for v in res.values(): v.pop("_s", None)
        res["lumos_coverage"] = dict(labelled_with_depth=int(dL.sum()), labelled=len(L), image_oof_finite=int(np.isfinite(Z["image"]).sum()))
        per_seed.append(dict(seed=sd, **res)); print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk in ("auc", "top30_css_patients", "auc_delta", "ci95")}) for k, v in res.items()}), flush=True)
    summ = {}
    for key in ("NOX+LUMOS_minus_NOX", "ALBUS+NOX+LUMOS_minus_ALBUS+NOX"):
        ds = [s[key] for s in per_seed]
        summ[key] = dict(auc_delta_mean=float(np.mean([d["auc_delta"] for d in ds])), ci95_lower_mean=float(np.mean([d["ci95"][0] for d in ds if d["ci95"]])),
                         ci95_upper_mean=float(np.mean([d["ci95"][1] for d in ds if d["ci95"]])), top30_patients_delta_mean=float(np.mean([d["top30_patients_delta"] for d in ds])))
        summ[key]["readmit"] = bool(summ[key]["ci95_lower_mean"] > 0 and summ[key]["top30_patients_delta_mean"] >= 0)
    out = dict(tool=TOOL, claim=CLAIM, rule="LUMOS re-admitted only if the mean lower 95 % bound of the paired AUC difference > 0 AND top-30 cSS patients not fewer (5 seeds)",
               design="component out-of-fold logits (5 patient folds per seed); combiner cross-fitted on the out-of-fold table with the same folds; unread candidates scored by the fold model of their patient",
               labelled=len(L), unread=len(U), patients=len(set(g)), seeds=per_seed, summary=summ, seconds=round(time.time() - t0))
    js(os.path.join(a.out, "final_l6_pair" + (("_without_" + a.exclude.replace(",", "_")) if a.exclude else "") + ".json"), dict(out, excluded=a.exclude or None))
    print(json.dumps(summ, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("prepare", "gather", "diag", "pair"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project")); ap.add_argument("--work", required=True); ap.add_argument("--out", default="")
    ap.add_argument("--pensieve", default=""); ap.add_argument("--epochs", type=int, default=20); ap.add_argument("--seeds", type=int, default=5); ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--exclude", default="", help="study codes left out of diag / pair (e.g. Study-027); output file names get a suffix")
    a = ap.parse_args(argv)
    a.work = os.path.abspath(os.path.expanduser(a.work)); a.base = os.path.abspath(os.path.expanduser(a.base))
    if not V1.FA._outside(a.base, a.work): sys.exit("refusing: the work folder must be outside the project and not synced")
    if a.out: os.makedirs(a.out, exist_ok=True)
    before = V1.PCR.dir_fingerprint(a.base)
    try:
        return dict(prepare=V1.cmd_prepare, gather=cmd_gather, diag=cmd_diag, pair=cmd_pair)[a.cmd](a)
    finally:
        if V1.PCR.dir_fingerprint(a.base) != before:
            print("LIVE PROJECT FILES CHANGED DURING THE RUN - STOP AND REPORT", flush=True); sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
