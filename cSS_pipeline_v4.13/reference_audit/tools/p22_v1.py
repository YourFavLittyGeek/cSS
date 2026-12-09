"""p22_v1.py - item 11 of P2.2: PERCIVAL v1 on CLONES of the 117 exams (Study-020 excluded). READ-ONLY on the live project.

Claim: development only, single expert reader, internal nested cross-validation. Not an independent or clinical validation.

  prepare   one APFS clone of the project (review, data, work, synthseg, percival, uscore + the identity REGISTRY, settings and the
            learning authorisation - never the vault, never patients.json) in --work/project; MRI of Pensieve exams copied from the drive,
            every file SHA-256-checked against its marker.
  labels    BEFORE re-detection, on the clone: the effective expert labels of every exam (percival_gui.label_summary = the app's ground
            truth rules) on the OLD candidates; the old lists are kept in --work/old.
  detect    per exam, on the clone: detect_css.py with the app's new defaults (pipe_env({}): P1 + P2.1 defaults); the live project is
            fingerprinted before and after every run. Calls are transferred with scripts/candidate_lineage.py ONLY (IoU >= 0.5, one-to-one
            "confident"); "possible" (split / merge / shift) and unmatched candidates stay NOT_REVIEWED (no label). Free-read exams: an arm-B
            run on a separate clone groups the R2 marks into lesions exactly as P2.1 (p21_verify), and every lesion is matched to the new
            shown candidates (clone_reconcile.MATCH_RULE).
  train     percival_gui.gather on the clone (the app's features and patches), the app's mark examples, meta.train_cycle with D2 on
            (the internal-validation partition is never read). nested.nested_crossfit is run inside train_cycle with score_extra = every
            candidate of the development patients' exams, so each exam gets a held-out ordering (calibration and thresholds fitted on the
            outer-training patients only). The model is saved as EXPERIMENTAL in --work only; it is never registered or activated.
  report    from the nested held-out predictions only: AUC / calibration / components; top-30 per patient and per lesion, PERCIVAL vs the
            ALBUS ordering (score_v4); hemisphere agreement with the free reads. --out gets study codes and counts only.
Usage: python reference_audit/tools/p22_v1.py {prepare,labels,detect,train,report} --base ~/Percival_project --work W [--pensieve P] [--out O]
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
import p1_free_read_analysis as FA  # noqa: E402
from p1_free_read_analysis import CR, PCR, PMV, PA, W, to_mark  # noqa: E402

TOOL = "p22_v1/1.0"
CLAIM = "development only, single expert reader, internal nested cross-validation (not an independent or clinical validation)"
EXCLUDED = {"Study-020": "processing problem (owner decision 2026-12-07)"}
DIRS = ("review", "data", "work", "synthseg", "percival", "uscore")
APP_FILES = ("app_data/identity/registry.json", "app_data/settings.json", "app_data/ml_authorization.json")
K = 30
SEED, N_BOOT = 20261208, 2000


def jl(p, d=None):
    try:
        with open(p) as f: return json.load(f)
    except Exception: return d


def js(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f: json.dump(o, f, indent=1, default=str)
    os.replace(p + ".tmp", p)


def exams(base):
    return sorted(c for c in (os.path.basename(p)[:-len("_candidates.csv")] for p in glob.glob(os.path.join(base, "review", "*_candidates.csv")))
                  if c not in EXCLUDED)


def clone_tree(src, dst):
    if os.path.exists(dst): raise SystemExit(f"refusing: {dst} exists")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = subprocess.run(["cp", "-cR", src, dst], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"clone failed: {r.stderr[:200]}")


# ------------------------------------------------------------------ prepare
def cmd_prepare(a):
    B, T = a.base, os.path.join(a.work, "project")
    for d in DIRS:
        if os.path.isdir(os.path.join(B, d)): clone_tree(os.path.join(B, d), os.path.join(T, d))
    for f in APP_FILES:
        if os.path.exists(os.path.join(B, f)):
            os.makedirs(os.path.dirname(os.path.join(T, f)), exist_ok=True); shutil.copy2(os.path.join(B, f), os.path.join(T, f))
    pens = []
    for s in exams(B):
        if not os.path.exists(os.path.join(T, "data", f"{s}_swi.nii")):
            n, src = CR.clone_inputs(B, s, T, a.pensieve)           # SHA-256-checked copy from the drive (raises "blocked: ..." otherwise)
            pens.append(dict(study=s, files=n, source=src))
    js(os.path.join(a.work, "state", "prepare.json"), dict(tool=TOOL, at=time.strftime("%Y-%m-%d %H:%M:%S"), exams=len(exams(B)), pensieve=pens))
    print(f"clone ready: {len(exams(B))} exams; {len(pens)} from Pensieve (SHA-256 checked)")


# ------------------------------------------------------------------ app engine on the clone
def init_pg(T):
    import percival_gui as PG
    R = jl(os.path.join(T, "app_data", "identity", "registry.json"), {})
    by_fk = {st.get("file_key"): st for st in (R.get("studies") or {}).values() if not st.get("retired")}
    def patient_of(c): return (by_fk.get(c) or {}).get("patient_uuid") or None
    def identity_of(c):
        st = by_fk.get(c)
        if not st: return dict(status="missing", patient=None, detail="no identity record")
        ok = bool((st.get("identity_confirmed") or {}).get("at")) or str(st.get("identity_basis", "")).startswith("import:")
        return dict(status="declared" if ok else "unconfirmed", patient=st.get("patient_uuid"), detail=str(st.get("identity_basis", "")))
    def fingerprint_of(c): return (by_fk.get(c) or {}).get("fingerprint", "")
    SET = jl(os.path.join(T, "app_data", "settings.json"), {}) or {}
    SET.setdefault("features", {})
    PG.init(B=T, SC=os.path.join(ROOT, "scripts"), SET=SET, patients=lambda: [dict(code=c) for c in exams(T)], is_reviewed=lambda c: True,
            label=lambda c: c, patient_of=patient_of, identity_of=identity_of, fingerprint_of=fingerprint_of, save_settings=lambda: None,
            notify=lambda *x: None, other_projects=lambda: [], ensure_local=lambda c: dict(ok=True))
    if not PG.STORE["ok"]: raise SystemExit("Percival store on the clone: " + PG.STORE["error"])
    return PG


# ------------------------------------------------------------------ labels (before re-detection)
def cmd_labels(a):
    T = os.path.join(a.work, "project"); PG = init_pg(T); out = {}
    for s in exams(T):
        L = PG.label_summary(s)
        out[s] = dict(labels={str(k): int(v) for k, v in (L.get("labels") or {}).items()}, state=L.get("state"), css=L.get("css"))
        d = os.path.join(a.work, "old")
        os.makedirs(d, exist_ok=True)
        for ext in ("csv", "nii.gz"):
            p = os.path.join(T, "review", f"{s}_candidates.{ext}")
            if os.path.exists(p): shutil.copy2(p, os.path.join(d, f"{s}_candidates.{ext}"))
    js(os.path.join(a.work, "state", "labels_old.json"), out)
    print(f"old labels: {len(out)} exams, {sum(len(v['labels']) for v in out.values())} labelled candidates, "
          f"{sum(sum(v['labels'].values()) for v in out.values())} cSS")


# ------------------------------------------------------------------ detect + lineage + free-read lesions
def cmd_detect(a):
    import candidate_lineage as CL
    B, T = a.base, os.path.join(a.work, "project"); N22 = PMV.new_defaults()
    if N22.get("CSS_ZONE_WM_MM") != "4" or N22.get("CSS_SOFT_E1_CORE") != "1":
        raise SystemExit(f"refusing: the app's new defaults are not the P2.1 decisions: {N22}")
    det = os.path.join(ROOT, "scripts", "detect_css.py")
    recs = {r["study"]: r for r in W.load(B) if r.get("phase") == "A" and r["study"] not in EXCLUDED}
    for s in exams(T):
        po = os.path.join(a.work, "state", "detect", f"{s}.json")
        if os.path.exists(po): continue
        t0 = time.time()
        man = jl(os.path.join(T, "review", f"{s}_manifest.json"), {}) or {}
        args = (man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"]
        before = PCR.dir_fingerprint(B)
        rc, dt, err = PCR.run(det, s, args, T, N22, a.python, a.timeout)
        if PCR.dir_fingerprint(B) != before:
            js(po, dict(study=s, status="LIVE FILES CHANGED - STOP")); print(s, "LIVE FILES CHANGED - STOP"); return 6
        if rc:
            js(po, dict(study=s, status="detector failed", tail=err[-200:])); print(s, "detector failed"); continue
        old = os.path.join(a.work, "old", f"{s}_candidates")
        L = CL.compute(s, old + ".csv", old + ".nii.gz", os.path.join(T, "review", f"{s}_candidates.csv"),
                       os.path.join(T, "review", f"{s}_candidates.nii.gz"), "pre-v1", "v1")
        js(os.path.join(a.work, "state", "lineage", f"{s}.json"), L)
        rec = dict(study=s, status="ok", detector_seconds=round(dt, 1) if isinstance(dt, (int, float)) else dt, lineage=L["summary"])
        if s in recs:
            try: rec["lesions"] = free_read_lesions(a, B, T, s, recs[s])
            except Exception as e: rec["lesions_error"] = f"{type(e).__name__}: {str(e)[:160]}"
        rec["seconds_total"] = round(time.time() - t0, 1); js(po, rec)
        print(s, "ok", L["summary"], f"lesions {len(rec.get('lesions') or [])}" if s in recs else "", f"{rec['seconds_total']}s", flush=True)
    return 0


def free_read_lesions(a, B, T, s, rec):
    """R2 marks -> lesions (arm-B grouping as p21_verify) -> new shown candidates matched (MATCH_RULE), per lesion"""
    tmp = os.path.join(a.work, "armb", f"{s}_{os.getpid()}")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        CR.clone_inputs(B, s, tmp, a.pensieve)
        man = jl(os.path.join(T, "review", f"{s}_manifest.json"), {}) or {}
        args = (man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"]
        before = PCR.dir_fingerprint(B)
        rc, _, err = PCR.run(os.path.join(ROOT, "scripts", "detect_css.py"), s, args, tmp, FA.ARMB_FLAGS, a.python, a.timeout)
        if PCR.dir_fingerprint(B) != before: raise RuntimeError("LIVE FILES CHANGED")
        if rc: raise RuntimeError("arm-B detector failed: " + err[-120:])
        grid = CR.Grid(os.path.join(T, "data", f"{s}_swi.nii")); grid.sid = s
        SN = CR.study_sets(grid, os.path.join(T, "review"), os.path.join(T, "work"), extent=False)
        SA = CR.study_sets(grid, os.path.join(tmp, "review"), os.path.join(tmp, "work"), extent=False)
        SEG = grid.load(os.path.join(T, "work", f"{s}_seg_swispace.nii.gz"))
        marks = []
        for l in rec.get("lesions") or []:
            mm = to_mark(l); fp = CR.footprint(mm, grid.shape)
            ob = sorted(CR.match(fp, SA["shown"], grid, centroids=SA["centroids"].get("shown")))
            marks.append(dict(m=mm, fp=fp, objects=ob, territory=PA.territory(fp, SEG, grid), hemi=mm.get("hemisphere")))
        out = []
        for gi, g in enumerate(PA.group_lesions(marks, np.array(grid.shape)) if marks else [], 1):
            ids = set()
            for i in g: ids |= set(CR.match(marks[i]["fp"], SN["shown"], grid, centroids=SN["centroids"].get("shown")))
            hs = [str(marks[i]["hemi"] or "") for i in g]
            out.append(dict(lesion=gi, n_marks=len(g), hemisphere=max(set(hs), key=hs.count) if hs else "", shown_cand_ids=sorted(int(x) for x in ids)))
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ train (nested CV inside train_cycle, with held-out ordering)
def transferred(a, s, old):
    """old labels -> new candidates through confident lineage only"""
    L = jl(os.path.join(a.work, "state", "lineage", f"{s}.json"), {}) or {}
    lab, n_conf, n_poss, n_none = {}, 0, 0, 0
    for r in L.get("old") or []:
        y = old.get(str(r["old_cand_id"]))
        if y is None: continue
        if r["status"] == "confident" and r.get("new_cand_id") is not None: lab[int(r["new_cand_id"])] = int(y); n_conf += 1
        elif r["status"] == "possible": n_poss += 1
        else: n_none += 1
    return lab, dict(confident=n_conf, possible_not_reviewed=n_poss, no_match=n_none)


def cmd_train(a):
    from uengine.percival import meta as MT, nested as NS
    if os.environ.get(MT.D2_ENV, "1") == "0": raise SystemExit("refusing: D2 must be on")
    T = os.path.join(a.work, "project"); PG = init_pg(T)
    old = jl(os.path.join(a.work, "state", "labels_old.json"), {})
    dev, extra, marks, cmarks, per = [], [], [], [], {}
    for s in exams(T):
        st = jl(os.path.join(a.work, "state", "detect", f"{s}.json"), {}) or {}
        if st.get("status") != "ok": per[s] = dict(status=st.get("status", "not run")); continue
        lab, tr = transferred(a, s, (old.get(s) or {}).get("labels") or {})
        g = PG.gather(s, labelled=False)
        G = {r["cand_id"]: r for r in g}
        pat = PG.IDS().patient(s); test = bool(pat) and PG._partition(pat) == "test"
        per[s] = dict(status="ok", candidates=len(g), labelled=sum(1 for c in lab if c in G), css=sum(v for c, v in lab.items() if c in G),
                      transfer=tr, partition="test" if test else "development", patient=bool(pat))
        if not pat: continue
        for r in g:
            if r["cand_id"] in lab: dev.append(dict(r, y=float(lab[r["cand_id"]])))
            if not test: extra.append(dict(r, y=None))
        try:
            E = PG._examples(s, dict(excluded=False, duplicate=False), rows=G)
            cr = PG.confirmed_mark_rows(s, E); mk = PG._lumos_marks(s, E)
            if cr:
                best = {r["cand_id"]: r for r in cr if r.get("maps") is not None}
                mk = [dict(m, maps=best[m["cand_id"]]["maps"], how=best[m["cand_id"]]["how"]) if m["cand_id"] in best else m for m in mk]
            if not test: marks += mk; cmarks += cr; marks += PG._lumos_rejects(s, test)
            per[s].update(marks=len(mk), confirmed_marks=len(cr))
        except Exception as e:
            per[s]["marks_error"] = f"{type(e).__name__}: {str(e)[:120]}"
        print(s, per[s].get("labelled"), "labelled", per[s].get("partition"), flush=True)
    feats, frozen = PG.component_configs()
    CAP = {}
    orig = NS.nested_crossfit
    def wrapped(d, **kw):
        rep, arr = orig(d, score_extra=extra, **kw); CAP["arr"] = arr; CAP["dev"] = d; return rep, arr
    NS.nested_crossfit = wrapped
    try:
        M = MT.train_cycle(dev, "v1-experimental", cnn_epochs=int(os.environ.get("CSS_PERCIVAL_EPOCHS", "30")),
                           progress=lambda m, p: print(f"  [{p:.2f}] {m}", flush=True), mins=PG._env_min(), features=feats, frozen=frozen,
                           previous=None, image_extra=marks, char_extra=cmarks, test_css_patients=None)
    finally:
        NS.nested_crossfit = orig
    M["status_note"] = "EXPERIMENTAL - trained on clones for item 11; never registered or activated"; M["claim"] = CLAIM
    os.makedirs(os.path.join(a.work, "model"), exist_ok=True)
    with open(os.path.join(a.work, "model", "v1_experimental_model.json"), "w") as f: json.dump(M, f, default=float)
    X = CAP["arr"]["extra"]; D = CAP["dev"]
    np.savez(os.path.join(a.work, "state", "nested_extra.npz"), p=X["p"], logit=X["logit"], fold=X["fold"], band=X["band"].astype(str), math=X["math"],
             study=np.array([r["study"] for r in extra]), cand=np.array([r["cand_id"] for r in extra]), patient=np.array([str(r["patient"]) for r in extra]),
             hemi=np.array([str(r.get("hemi", "")) for r in extra]))
    np.savez(os.path.join(a.work, "state", "nested_dev.npz"), p=CAP["arr"]["p"], y=np.array([r["y"] for r in D]), study=np.array([r["study"] for r in D]),
             cand=np.array([r["cand_id"] for r in D]), patient=np.array([str(r["patient"]) for r in D]), math=np.array([r["math"] for r in D]))
    js(os.path.join(a.work, "state", "train.json"), dict(per=per, n_dev=len(dev), n_extra=len(extra), n_marks=len(marks), n_confirmed_marks=len(cmarks),
                                                         features=feats, frozen=frozen, d2=True))
    print(f"trained: {len(dev)} development rows, {len(extra)} candidates with a held-out ordering")
    return 0


# ------------------------------------------------------------------ report (nested held-out predictions only)
def kappa(a, b):
    a, b = np.asarray(a, int), np.asarray(b, int)
    if not len(a): return None
    po = float((a == b).mean()); pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return None if pe >= 1 else round((po - pe) / (1 - pe), 3)


def cmd_report(a):
    from uengine.percival import validation as V
    B, T = a.base, os.path.join(a.work, "project")
    M = jl(os.path.join(a.work, "model", "v1_experimental_model.json"))
    TR = jl(os.path.join(a.work, "state", "train.json")); X = dict(np.load(os.path.join(a.work, "state", "nested_extra.npz"), allow_pickle=False))
    old = jl(os.path.join(a.work, "state", "labels_old.json"), {})
    recs = {r["study"]: r for r in W.load(B) if r.get("phase") == "A" and r["study"] not in EXCLUDED}
    st, cid, pp, mt = X["study"].astype(str), X["cand"].astype(int), X["p"].astype(float), X["math"].astype(float)
    pat_of = {s: p for s, p in zip(st, X["patient"].astype(str))}
    scored = np.isfinite(pp)
    # candidate labels on the scored exams (transferred calls)
    lab = {}
    for s in sorted(set(st)):
        l, _ = transferred(a, s, (old.get(s) or {}).get("labels") or {}); lab[s] = l
    y = np.array([lab.get(s, {}).get(int(c), 0) for s, c in zip(st, cid)], float)      # uncalled = not counted as cSS (never a negative label)
    def ranks(score, tie=None):
        R = np.full(len(st), 10 ** 6)
        for e in np.unique(st):
            i = np.where(st == e)[0]
            key = sorted(i, key=lambda j: (0 if np.isfinite(score[j]) else 1, -(score[j] if np.isfinite(score[j]) else 0.0), -(tie[j] if tie is not None else 0.0), j))
            for r_, j in enumerate(key, 1): R[j] = r_
        return R
    m = scored
    A_tk = V.top_k(y[m], mt[m], st[m], X["patient"][m], k=K)
    P_tk = V.top_k(y[m], pp[m], st[m], X["patient"][m], k=K, tie=mt[m])
    G = V.top_k_gates(A_tk, P_tk)
    rk = {"albus": ranks(np.where(m, mt, np.nan)), "percival": ranks(np.where(m, pp, np.nan), mt)}
    idx = {(s, int(c)): i for i, (s, c) in enumerate(zip(st, cid))}
    # free-read lesions + hemispheres
    L, H, ex_fr = [], [], dict(evaluated=[], not_evaluated={})
    for s, rec in sorted(recs.items()):
        d = jl(os.path.join(a.work, "state", "detect", f"{s}.json"), {}) or {}
        if d.get("status") != "ok" or "lesions" not in d: ex_fr["not_evaluated"][s] = d.get("lesions_error") or d.get("status") or "not run"; continue
        ii = [i for i in range(len(st)) if st[i] == s]
        if not ii or not np.isfinite(pp[ii]).any():
            ex_fr["not_evaluated"][s] = ((TR["per"].get(s) or {}).get("partition") == "test" and "internal-validation partition (D2: not read)") or "no held-out ordering"
            continue
        ex_fr["evaluated"].append(s); pat = pat_of.get(s)
        for les in d["lesions"]:
            js_ = [idx[(s, c)] for c in les["shown_cand_ids"] if (s, c) in idx]
            L.append(dict(study=s, patient=pat, hemisphere=les["hemisphere"], shown=bool(js_),
                          albus=min((int(rk["albus"][j]) for j in js_), default=None), percival=min((int(rk["percival"][j]) for j in js_), default=None)))
        for h in ("L", "R"):
            gr = int(((rec.get("hemispheres") or {}).get(h) or {}).get("grade") or 0)
            hi = [i for i in ii if str(X["hemi"][i]).upper().startswith(h)]
            green = any(str(X["band"][i]) == "green" for i in hi); notred = any(str(X["band"][i]) in ("green", "yellow") for i in hi)
            H.append(dict(study=s, hemi=h, truth=int(gr > 0), green=int(green), not_red=int(notred)))
    def lesion_sens(key, sub=None):
        U = [x for x in L if sub is None or x["study"] in sub]
        return (sum(1 for x in U if x[key] is not None and x[key] <= K) / len(U)) if U else None
    pos_pat = sorted({pat_of[s] for s, r in recs.items() if s in ex_fr["evaluated"]
                      and any(int(((r.get("hemispheres") or {}).get(h) or {}).get("grade") or 0) > 0 for h in ("L", "R"))})
    found = {k: sorted({x["patient"] for x in L if x[k] is not None and x[k] <= K}) for k in ("albus", "percival")}
    lost = sorted(set(found["albus"]) - set(found["percival"]))
    # patient bootstrap of the lesion-sensitivity difference
    rng = np.random.default_rng(SEED); pats = sorted({x["patient"] for x in L}); D = []
    byp = {p_: [x for x in L if x["patient"] == p_] for p_ in pats}
    for _ in range(N_BOOT if pats else 0):
        smp = [x for p_ in rng.choice(pats, len(pats)) for x in byp[p_]]
        if smp: D.append(sum(1 for x in smp if x["percival"] is not None and x["percival"] <= K) / len(smp) - sum(1 for x in smp if x["albus"] is not None and x["albus"] <= K) / len(smp))
    hk = lambda key: dict(n=len(H), agree=sum(1 for x in H if x[key] == x["truth"]), kappa=kappa([x[key] for x in H], [x["truth"] for x in H]),
                          tp=sum(1 for x in H if x[key] and x["truth"]), fp=sum(1 for x in H if x[key] and not x["truth"]),
                          fn=sum(1 for x in H if not x[key] and x["truth"]), tn=sum(1 for x in H if not x[key] and not x["truth"]))
    nest = M.get("nested") or {}
    tr_sum = {k: sum((v.get("transfer") or {}).get(k, 0) for v in TR["per"].values()) for k in ("confident", "possible_not_reviewed", "no_match")}
    out = dict(tool=TOOL, claim=CLAIM, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), excluded=EXCLUDED, d2=TR.get("d2"),
               exams=dict(total=len(exams(T)), detected_ok=sum(1 for v in TR["per"].values() if v.get("status") == "ok"),
                          development=sum(1 for v in TR["per"].values() if v.get("partition") == "development"),
                          internal_validation_not_read=sum(1 for v in TR["per"].values() if v.get("partition") == "test")),
               labels=dict(old_labelled=sum(len(v["labels"]) for v in old.values()), transfer=tr_sum, development_rows=TR["n_dev"],
                           development_css=int(sum(v.get("css", 0) for v in TR["per"].values() if v.get("partition") == "development"))),
               model=dict(version=M.get("version"), status="experimental (never registered, never activated)",
                          chosen_meta=(M.get("discovery") or {}).get("chosen"), families=M.get("families") or (M.get("components") or {}).get("families"),
                          nox=(M.get("features") or {}), lumos_input=(M.get("features") or {}).get("lumos_input"), marks_decision=M.get("marks"),
                          code_sha256_digest=(M.get("code_sha256") or {}).get("digest")),
               nested=dict(percival={k: nest.get("percival", {}).get(k) for k in ("auc", "auc_ci", "brier", "logloss", "fold_auc", "at_red_cut", "at_green_cut", "calibration_curve", "n")},
                           components={c: {k: v.get(k) for k in ("auc", "auc_ci", "n")} for c, v in (nest.get("components") or {}).items()},
                           ablation={n: {k: v.get(k) for k in ("auc", "auc_ci", "vs_percival")} for n, v in (nest.get("ablation") or {}).items()},
                           support=nest.get("support"), stability_warnings=nest.get("stability_warnings"),
                           folds=[{k: f.get(k) for k in ("fold", "families", "meta", "calibration", "thresholds", "n_train", "n_heldout", "skipped")} for f in nest.get("folds") or []]),
               top30_candidate_labels=dict(albus={k: v for k, v in A_tk.items() if k != "caught_patients"}, percival={k: v for k, v in P_tk.items() if k != "caught_patients"},
                                           gates=G, basis="cSS = transferred expert calls; uncalled candidates are not cSS labels and not negatives"),
               free_read=dict(exams_evaluated=len(ex_fr["evaluated"]), not_evaluated=ex_fr["not_evaluated"], lesions=len(L),
                              lesions_shown=sum(1 for x in L if x["shown"]),
                              top30_lesion_sensitivity=dict(albus=lesion_sens("albus"), percival=lesion_sens("percival"),
                                                            difference_ci95=[round(float(np.percentile(D, 2.5)), 4), round(float(np.percentile(D, 97.5)), 4)] if D else None),
                              css_patients=len(pos_pat), patients_found_top30=dict(albus=len(set(found["albus"]) & set(pos_pat)), percival=len(set(found["percival"]) & set(pos_pat))),
                              patients_lost_vs_albus=len(lost),
                              hemisphere_agreement=dict(green=hk("green"), not_red=hk("not_red"),
                                                        rule="hemisphere positive = any of its candidates in the held-out fold's green band (or: not red)")))
    if a.out:
        js(os.path.join(a.out, "p22_v1_summary.json"), out)
        js(os.path.join(a.out, "p22_v1_per_exam.json"), {s: {k: v for k, v in d.items() if k != "patient"} for s, d in TR["per"].items()})
    print(json.dumps({k: out[k] for k in ("exams", "labels", "top30_candidate_labels")}, indent=1, default=str)[:3000])
    print(json.dumps(out["free_read"], indent=1, default=str)[:3000])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "labels", "detect", "train", "report"])
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project")); ap.add_argument("--work", required=True)
    ap.add_argument("--pensieve", default=None); ap.add_argument("--out", default=None)
    ap.add_argument("--python", default=sys.executable); ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args(argv)
    a.base = os.path.abspath(os.path.expanduser(a.base)); a.work = os.path.abspath(os.path.expanduser(a.work))
    if a.work.startswith(a.base + os.sep) or any(x in a.work for x in FA.SYNCED): raise SystemExit("refusing: --work inside the project or a synced folder")
    return dict(prepare=cmd_prepare, labels=cmd_labels, detect=cmd_detect, train=cmd_train, report=cmd_report)[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
