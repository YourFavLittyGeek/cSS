"""p1_analysis.py - P1 WP3 (soft-rule budget simulation), WP4 (lesion-level counting + adjudication list), WP5 (generation stages
of the never-generated marks). READ-ONLY: reads the live review/ (marks, calls, production lists) and work/ (generation bits,
labels, pial distance), the P1 arm-B cache (p1_clone_runs.py) and the P0 mark reconciliation; writes only into --out (JSON with
study codes and counts) and --local (Mac-local adjudication list). review/ and work/ are fingerprinted before and after.

Lesion grouping (WP4): within one study, two marks belong to one lesion when (a) they match the same arm-B object (MATCH_RULE of
clone_reconcile: overlap after one dilation, or centroid <= 5 mm), or (b) their footprints touch after one dilation AND lie in the
same sulcal territory (Destrieux label of the nearest cortex; Desikan-Killiany when no Destrieux map). Transitive (union-find).

Usage:
  python reference_audit/tools/p1_analysis.py budget  --base B --cache C --out O
  python reference_audit/tools/p1_analysis.py lesions --base B --cache C --out O --local L
  python reference_audit/tools/p1_analysis.py stages  --base B --cache C --out O
  [--pensieve /Volumes/Percival/PERCIVAL_VAULT] [--recon audit/p0_results/clone_mark_reconciliation.csv]
"""
import argparse
import csv
import glob
import json
import math
import os
import shutil
import sys
import time
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts")); sys.path.insert(0, HERE)
import albus_rules as AR  # noqa: E402
import clone_reconcile as CR  # noqa: E402

TOOL = "p1_analysis/1.0"
BUDGETS = (10, 20, 30, 50, 100)
N_BOOT, SEED = 2000, 20261203
FIVE_ORDER = ["shown_core", "generated_extent_incomplete", "rule_only", "gate_only", "not_generated"]
REFERENCE = ("expert missed-cSS marks: incidental, candidate-anchored floor drawn during candidate review by one reader (R1, who also "
             "set the thresholds) - NOT a reference standard; all 117 exams are development data; no validation claim")
DK = {1: "bankssts", 2: "caudalanteriorcingulate", 3: "caudalmiddlefrontal", 5: "cuneus", 6: "entorhinal", 7: "fusiform", 8: "inferiorparietal",
      9: "inferiortemporal", 10: "isthmuscingulate", 11: "lateraloccipital", 12: "lateralorbitofrontal", 13: "lingual", 14: "medialorbitofrontal",
      15: "middletemporal", 16: "parahippocampal", 17: "paracentral", 18: "parsopercularis", 19: "parsorbitalis", 20: "parstriangularis",
      21: "pericalcarine", 22: "postcentral", 23: "posteriorcingulate", 24: "precentral", 25: "precuneus", 26: "rostralanteriorcingulate",
      27: "rostralmiddlefrontal", 28: "superiorfrontal", 29: "superiorparietal", 30: "superiortemporal", 31: "supramarginal", 32: "frontalpole",
      33: "temporalpole", 34: "transversetemporal", 35: "insula"}
LOBE = {}
for k in (3, 12, 14, 17, 18, 19, 20, 24, 27, 28, 32): LOBE[k] = "frontal"
for k in (8, 22, 25, 29, 31): LOBE[k] = "parietal"
for k in (1, 6, 7, 9, 15, 16, 30, 33, 34): LOBE[k] = "temporal"
for k in (5, 11, 13, 21): LOBE[k] = "occipital"
for k in (2, 10, 23, 26): LOBE[k] = "cingulate"
LOBE[35] = "insula"


# ------------------------------------------------------------------------------------------------------------------ io
def rows(p):
    return CR.rows(p) if os.path.exists(p) else []


def jread(p):
    return CR.jread(p)


def fingerprint(base):
    return CR.fingerprint(base)


def work_file(base, sid, name, pensieve, scratch):
    """live work/<sid>_<name>, else the study's sha256-checked Pensieve copy (read-only source, copied to scratch)"""
    p = os.path.join(base, "work", f"{sid}_{name}")
    if os.path.exists(p):
        return p, "project"
    marker = jread(os.path.join(base, "review", f"{sid}_pensieve.json")) or {}
    if not marker.get("vault_rel") or not pensieve or not os.path.isdir(pensieve):
        return None, "blocked: not on this Mac"
    files = marker.get("files")
    files = json.loads(files.replace("'", '"')) if isinstance(files, str) else (files or [])
    for f in files:
        if f.get("rel") == f"work/{sid}_{name}":
            d = os.path.join(scratch, sid, os.path.basename(f["rel"])); os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(os.path.join(pensieve, marker["vault_rel"], f["rel"]), d)
            if f.get("sha256") and CR.sha_file(d) != f["sha256"]:
                return None, "blocked: Pensieve copy sha256 differs"
            return d, "pensieve (sha256-verified)"
    return None, "blocked: not in the Pensieve marker"


def swi_path(base, sid, pensieve, scratch):
    for n in (f"{sid}_swi.nii", f"{sid}_swi.nii.gz"):
        p = os.path.join(base, "data", n)
        if os.path.exists(p):
            return p
    marker = jread(os.path.join(base, "review", f"{sid}_pensieve.json")) or {}
    if marker.get("vault_rel") and pensieve and os.path.isdir(pensieve):
        for n in (f"data/{sid}_swi.nii", f"data/{sid}_swi.nii.gz"):
            q = os.path.join(pensieve, marker["vault_rel"], n)
            if os.path.exists(q):
                return q                       # header only is used (grid); read-only
    return None


def load_float(grid, p):
    if not p:
        return None
    im = grid.nib.load(p)
    if im.shape[:3] != grid.native.shape[:3] or not np.allclose(im.affine, grid.native.affine, atol=1e-3):
        from nibabel.processing import resample_from_to
        return np.asarray(resample_from_to(im, (grid.shape, grid.affine), order=1).dataobj, np.float32)
    return np.asarray(grid.nib.as_closest_canonical(im).dataobj, np.float32)


def recon_marks(path):
    return {(r["study"], str(r["missed_id"])): r for r in rows(path)}


def study_marks(rv, sid):
    out = []
    for p in sorted(glob.glob(os.path.join(rv, f"{sid}_missed_by_*.csv"))):
        for m in rows(p):
            if (m.get("status") or "active") == "active":
                out.append(m)
    return out


def armb(cache, sid, grid):
    """arm-B objects of the P1 cache with the production-equivalent fate (E12 known from e12_first_pass_mm3)"""
    d = os.path.join(cache, sid)
    man, qc = jread(os.path.join(d, f"{sid}_manifest.json")), jread(os.path.join(d, f"{sid}_qc.json"))
    ctx = AR.context_from_records(man, qc)
    ctx = AR.Context(**{**ctx.__dict__, "keep_all": False})
    lab = grid.load(os.path.join(d, f"{sid}_candidates.nii.gz"))
    objs = {}
    for r in rows(os.path.join(d, f"{sid}_candidates.csv")):
        v = AR.num(r.get("e12_first_pass_mm3"))
        r = dict(r, _band=str(bool(v > AR.E12_MM3)) if AR.fin(v) else "")
        P = AR.predicates(r, ctx)
        fired = [x for x in AR.active_rules(ctx) if P.get(x)]
        soft = str(r.get("soft_gate_fail") or "")
        objs[str(r["cand_id"])] = dict(id=str(r["cand_id"]), score=AR.num(r.get("score")), soft=soft, fired=fired,
                                      prod=AR.first_match(r, ctx, unknown="raise", preds=P),
                                      hard=any(x in AR.SOFT_HARD for x in fired))
    return dict(lab=lab, objs=objs, centroids=CR.label_centroids(lab, grid) if lab is not None else {}, ctx=ctx)


def mark_objects(fp, A, grid):
    return sorted(str(i) for i in CR.match(fp, A["lab"], grid, centroids=A["centroids"]))


def boot_ci(per_study, stat, n=N_BOOT, seed=SEED):
    if not per_study:
        return None
    rng = np.random.default_rng(seed); vals = []
    for _ in range(n):
        s = [per_study[i] for i in rng.integers(0, len(per_study), len(per_study))]
        v = stat(s)
        if v is not None and math.isfinite(v):
            vals.append(v)
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)] if vals else None


# ------------------------------------------------------------------------------------------------------------------ marks
def load_study(base, cache, sid, pensieve, scratch, recon):
    rv = os.path.join(base, "review")
    sp = swi_path(base, sid, pensieve, scratch)
    if sp is None or not os.path.isdir(os.path.join(cache, sid)):
        return None
    grid = CR.Grid(sp); grid.sid = sid
    A = armb(cache, sid, grid)
    terr_p, _ = work_file(base, sid, "a2009s_swispace.nii.gz", pensieve, scratch)
    seg_p, _ = work_file(base, sid, "seg_swispace.nii.gz", pensieve, scratch)
    T = grid.load(terr_p) if terr_p else None
    SEG = grid.load(seg_p) if seg_p else None
    marks = []
    for m in study_marks(rv, sid):
        fp = CR.footprint(m, grid.shape)
        key = (sid, str(m.get("missed_id")))
        marks.append(dict(study=sid, missed_id=str(m.get("missed_id")), shape=m.get("shape") or "point", fp=fp,
                          objects=mark_objects(fp, A, grid), five=(recon.get(key) or {}).get("five_class"),
                          p0_rules=(recon.get(key) or {}).get("rules") or "", p0_gates=(recon.get(key) or {}).get("gates") or "",
                          territory=territory(fp, T if T is not None else SEG, grid), terr_src="destrieux" if T is not None else "dk"))
    return dict(grid=grid, A=A, marks=marks, seg=SEG)


def territory(fp, L, grid, r_mm=3.0):
    """sulcal territory: the most frequent cortical label within r_mm of the footprint (0 if none)"""
    if L is None or not len(fp):
        return 0
    from scipy import ndimage as ndi
    M = np.zeros(grid.shape, bool); M[tuple(fp.T)] = True
    vox = np.abs(np.diag(grid.affine)[:3])
    it = max(1, int(round(r_mm / float(vox.min()))))
    lo = np.maximum(fp.min(0) - it - 1, 0); hi = np.minimum(fp.max(0) + it + 2, grid.shape)
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    D = ndi.binary_dilation(M[sl], iterations=it)
    v = L[sl][D]; v = v[(v >= 1000)]
    return int(Counter(v.tolist()).most_common(1)[0][0]) if len(v) else 0


def group_lesions(marks, shape):
    """union-find: same arm-B object, or touching footprints (one dilation) in the same territory"""
    from scipy import ndimage as ndi
    n = len(marks); par = list(range(n))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i

    def u(i, j):
        par[f(i)] = f(j)
    D = []
    for m in marks:
        if len(m["fp"]):
            lo = np.maximum(m["fp"].min(0) - 2, 0); hi = np.minimum(m["fp"].max(0) + 3, shape)
            B = np.zeros(tuple(hi - lo), bool); B[tuple((m["fp"] - lo).T)] = True
            B = ndi.binary_dilation(B)
            D.append(set(map(tuple, (np.argwhere(B) + lo).tolist())))
        else:
            D.append(set())
    for i in range(n):
        for j in range(i + 1, n):
            if set(marks[i]["objects"]) & set(marks[j]["objects"]):
                u(i, j)
            elif marks[i]["territory"] and marks[i]["territory"] == marks[j]["territory"] and (D[i] & set(map(tuple, marks[j]["fp"].tolist()))):
                u(i, j)
    groups = defaultdict(list)
    for i in range(n):
        groups[f(i)].append(i)
    return [sorted(g) for g in groups.values()]


def all_marks(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    recon = recon_marks(a.recon)
    sids = sorted({k[0] for k in recon}) or sorted({os.path.basename(p).split("_missed_by_")[0] for p in glob.glob(os.path.join(rv, "*_missed_by_*.csv"))})
    out, blocked = {}, {}
    for s in sids:
        st = load_study(B, a.cache, s, a.pensieve, a.scratch, recon)
        if st is None:
            blocked[s] = "blocked: SWI or arm-B cache not available"; continue
        st["lesions"] = group_lesions(st["marks"], st["grid"].shape)
        out[s] = st
    return out, blocked


# ------------------------------------------------------------------------------------------------------------------ WP3
def budget(a, S):
    """marks / lesions recovered within the top K objects per study: (a) production order, (b) soft-rule order"""
    per_study = []
    for s, st in sorted(S.items()):
        O = st["A"]["objs"]
        by_score = sorted(O.values(), key=lambda o: (-(o["score"] if AR.fin(o["score"]) else -1e9), int(o["id"])))
        prod = [o["id"] for o in by_score if not o["prod"] and not o["soft"]]
        soft = [o["id"] for o in by_score if not o["soft"] and not o["hard"] and not o["fired"]] + \
               [o["id"] for o in by_score if not o["soft"] and not o["hard"] and o["fired"]]
        soft_g = soft + [o["id"] for o in by_score if o["soft"] and not o["hard"]]
        rec = dict(study=s, n_prod=len(prod), n_soft=len(soft), n_soft_gates=len(soft_g), K={})
        for K in BUDGETS:
            tops = {"production": set(prod[:K]), "soft_rules": set(soft[:K]), "soft_rules_then_gates": set(soft_g[:K])}
            r = {}
            for arm, top in tops.items():
                mk = [bool(set(m["objects"]) & top) for m in st["marks"]]
                lz = [any(mk[i] for i in g) for g in st["lesions"]]
                r[arm] = dict(marks=sum(mk), lesions=sum(lz), reviewed=len(top), extra_vs_production=len(top - set(prod)))
            rec["K"][K] = r
        rec["n_marks"] = len(st["marks"]); rec["n_lesions"] = len(st["lesions"])
        rec["all_soft"] = dict(marks=sum(1 for m in st["marks"] if set(m["objects"]) & set(soft)),
                               lesions=sum(1 for g in st["lesions"] if any(set(st["marks"][i]["objects"]) & set(soft) for i in g)))
        per_study.append(rec)
    table = {}
    for K in BUDGETS:
        row = {}
        for unit, nkey in (("lesions", "n_lesions"), ("marks", "n_marks")):
            for arm in ("production", "soft_rules", "soft_rules_then_gates"):
                x = sum(p["K"][K][arm][unit] for p in per_study); n = sum(p[nkey] for p in per_study)
                row[f"{unit}_{arm}"] = dict(recovered=x, of=n, share=round(x / n, 4) if n else None,
                                            ci95=boot_ci(per_study, lambda L, K=K, arm=arm, unit=unit, nkey=nkey: (sum(p["K"][K][arm][unit] for p in L) / sum(p[nkey] for p in L)) if sum(p[nkey] for p in L) else None))
            row[f"{unit}_gain_soft_minus_production"] = dict(
                n=sum(p["K"][K]["soft_rules"][unit] - p["K"][K]["production"][unit] for p in per_study),
                ci95=boot_ci(per_study, lambda L, K=K, unit=unit, nkey=nkey: (sum(p["K"][K]["soft_rules"][unit] - p["K"][K]["production"][unit] for p in L) / sum(p[nkey] for p in L)) if sum(p[nkey] for p in L) else None))
        for arm in ("production", "soft_rules", "soft_rules_then_gates"):
            row[f"objects_reviewed_{arm}"] = sum(p["K"][K][arm]["reviewed"] for p in per_study)
            row[f"extra_objects_vs_production_{arm}"] = sum(p["K"][K][arm]["extra_vs_production"] for p in per_study)
        row["extra_objects_per_study_soft_rules"] = round(row["extra_objects_vs_production_soft_rules"] / max(1, len(per_study)), 2)
        row["extra_objects_per_study_ci95"] = boot_ci(per_study, lambda L, K=K: sum(p["K"][K]["soft_rules"]["extra_vs_production"] for p in L) / len(L))
        table[str(K)] = row
    return dict(per_study=per_study, table=table,
                no_budget=dict(lesions_production=sum(p["K"][100]["production"]["lesions"] for p in per_study) if per_study else 0,
                               lesions_any_soft_rule_object=sum(p["all_soft"]["lesions"] for p in per_study),
                               marks_any_soft_rule_object=sum(p["all_soft"]["marks"] for p in per_study)),
                definitions=dict(production="arm-B objects that production shows (no rule fires in production order, no generation gate), by score",
                                 soft_rules="CSS_SOFT_RULES=1 + ordering option: objects without any rule flag by score, then rule-flagged objects by score; "
                                            "objects firing a hard rule (E1, E16) and gate-dropped objects are not listed (gates unchanged)",
                                 soft_rules_then_gates="soft_rules, then gate-dropped (soft-gate) objects by score - the 'below budget' list",
                                 recovered="a mark / lesion counts as recovered within K when an object in the top K matches it (MATCH_RULE)",
                                 extra="objects in the top K that production does not show (review workload), not false positives: never read",
                                 ci="study-clustered bootstrap (2000, seed 20261203), percentile 95 %"))


# ------------------------------------------------------------------------------------------------------------------ WP4
def lesions(a, S):
    per = []
    mark_level = Counter(); les_level = Counter(); les_rules = Counter(); les_gates = Counter(); mark_rules = Counter(); mark_gates = Counter()
    armb_rules_les = Counter()
    for s, st in sorted(S.items()):
        for m in st["marks"]:
            mark_level[m["five"] or "unmatched_in_p0"] += 1
            if m["five"] == "rule_only": mark_rules[m["p0_rules"] or "?"] += 1
            if m["five"] == "gate_only": mark_gates[m["p0_gates"] or "?"] += 1
        for g in st["lesions"]:
            ms = [st["marks"][i] for i in g]
            cls = min((m["five"] for m in ms if m["five"] in FIVE_ORDER), key=FIVE_ORDER.index, default="unmatched_in_p0")
            les_level[cls] += 1
            objs = sorted({o for m in ms for o in m["objects"]})
            fired = sorted({r for o in objs for r in st["A"]["objs"][o]["fired"]}, key=lambda r: AR.ORDER.index(r))
            if cls == "rule_only":
                les_rules["+".join(sorted({x for m in ms for x in (m["p0_rules"] or "?").split("+")}))] += 1
                armb_rules_les["+".join(fired) or "none"] += 1
            if cls == "gate_only":
                les_gates["+".join(sorted({x for m in ms for x in (m["p0_gates"] or "?").split("+")}))] += 1
            per.append(dict(study=s, lesion=len([p for p in per if p["study"] == s]) + 1, n_marks=len(ms), five_class=cls,
                            marks=[m["missed_id"] for m in ms], territory_source=ms[0]["terr_src"], armb_objects=len(objs), armb_rules_fired=fired))
    return dict(n_marks=sum(mark_level.values()), n_lesions=sum(les_level.values()),
                five_class=dict(marks=dict(mark_level), lesions=dict(les_level)),
                rule_only=dict(marks_by_p0_rules=dict(mark_rules), lesions_by_p0_rules=dict(les_rules), lesions_by_armb_rules_fired_e12_known=dict(armb_rules_les)),
                gate_only=dict(marks_by_p0_gates=dict(mark_gates), lesions_by_p0_gates=dict(les_gates)),
                lesion_size=dict(Counter(p["n_marks"] for p in per)), per_lesion=per,
                grouping="same arm-B object (MATCH_RULE) OR footprints touching after one dilation in the same sulcal territory "
                         "(Destrieux label of the nearest cortex within 3 mm; DK when no Destrieux map); transitive",
                lesion_class_rule="a lesion takes the best class of its marks: " + " > ".join(FIVE_ORDER))


def adjudication(a, S):
    """Mac-local list: marks overlapping a shown production candidate that a reviewer called something other than cSS. No relabelling."""
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review"); out = []
    for s, st in sorted(S.items()):
        g = st["grid"]
        shown = g.load(os.path.join(rv, f"{s}_candidates.nii.gz"))
        if shown is None:
            continue
        cen = CR.label_centroids(shown, g)
        calls = defaultdict(set)
        for i, p in enumerate(sorted(glob.glob(os.path.join(rv, f"{s}_calls_*.csv")))):
            for r in rows(p):
                c = str(r.get("call") or "").strip()
                if c:
                    calls[str(r.get("cand_id"))].add((f"reader_file_{i + 1}", c))
        for m in st["marks"]:
            for cid in sorted(CR.match(m["fp"], shown, g, centroids=cen)):
                cs = calls.get(str(cid), set())
                bad = sorted({c for _, c in cs if c.split(":")[0] not in ("cSS", "C")})
                if bad:
                    out.append(dict(study=s, missed_id=m["missed_id"], candidate=cid, calls_not_cSS=";".join(bad),
                                    conflict="missed-cSS mark overlaps a shown candidate called " + "/".join(bad),
                                    microbleed="Microbleed" in bad or "MB" in bad))
    return out


# ------------------------------------------------------------------------------------------------------------------ WP5
STEP_BITS = dict(zone=1, rim=2, wm=4, dark_weak=8, dark_strong=16, ridge_weak=32, ridge_strong=64, kept=128)


def stages(a, S):
    from scipy import ndimage as ndi
    B = os.path.abspath(os.path.expanduser(a.base)); per = []; gen_check = {}
    for s, st in sorted(S.items()):
        ng = [m for m in st["marks"] if m["five"] == "not_generated"]
        if not ng:
            continue
        g = st["grid"]
        gp, src = work_file(B, s, "gen.nii.gz", a.pensieve, a.scratch)
        G = g.load(gp) if gp else None
        cg = os.path.join(a.cache, s, f"{s}_gen.nii.gz")
        if G is not None and os.path.exists(cg):
            gen_check[s] = bool((g.load(cg) == G).all())
        if G is None:
            for m in ng: per.append(dict(study=s, missed_id=m["missed_id"], stage="blocked: no generation record", source=src))
            continue
        G = G.astype(np.uint8)
        psd_p, _ = work_file(B, s, "pial_sd.nii.gz", a.pensieve, a.scratch)
        PSD = load_float(g, psd_p) if psd_p else None
        vox = np.sqrt((g.affine[:3, :3] ** 2).sum(0))
        zone = (G & 1) > 0
        edt_zone = ndi.distance_transform_edt(~zone, sampling=vox) if zone.any() else None
        weak = zone & ((G & 8) > 0) & ((G & 32) > 0)
        strong = zone & ((G & 16) > 0) & ((G & 64) > 0)
        wl, _ = ndi.label(weak, structure=np.ones((3, 3, 3), bool))
        seeded = set(np.unique(wl[strong]).tolist()) - {0}
        # slice normal: the native slice axis (array axis 2) in world space
        nat = np.cross(g.native.affine[:3, 0], g.native.affine[:3, 1]); snorm = nat / np.linalg.norm(nat)   # normal of the acquired slice plane
        thick = float(g.native.header.get_zooms()[2])
        for m in ng:
            fp = m["fp"]
            M = np.zeros(g.shape, bool); M[tuple(fp.T)] = True; D = ndi.binary_dilation(M)
            b = G[D]
            fr = {k: round(float(((b & v) > 0).mean()), 3) for k, v in STEP_BITS.items()}
            if fr["kept"] > 0:
                stage = "seed kept at generation, object dropped by a hard gate (G0 / G4)"
            elif fr["zone"] == 0:
                stage = "outside the search zone"
            elif not (((b & 1) > 0) & ((b & 8) > 0)).any():
                stage = "not dark enough (no zone voxel with z < -2)"
            elif not (((b & 1) > 0) & ((b & 8) > 0) & ((b & 32) > 0)).any():
                stage = "no ridge (no dark zone voxel above the weak ridge percentile)"
            else:
                comps = set(np.unique(wl[D]).tolist()) - {0}
                stage = "weak component without a strong seed (hysteresis)" if not (comps & seeded) else "seeded component, not kept (hemisphere split)"
            dz = None
            if stage == "outside the search zone" and edt_zone is not None:
                dz = round(float(edt_zone[M].min()), 1)
            sub = None
            if stage == "outside the search zone":
                sub = "skull-strip rim" if fr["rim"] >= 0.5 else ("WM / deep-nucleus label" if fr["wm"] >= 0.5 else "beyond the pial band")
            cos2 = None
            if PSD is not None:
                c = np.round(fp.mean(0)).astype(int); lo = np.maximum(c - 3, 0); hi = np.minimum(c + 4, g.shape)
                patch = PSD[tuple(slice(x, y) for x, y in zip(lo, hi))].astype(float)
                if min(patch.shape) >= 3:
                    gr = np.array([np.gradient(patch, axis=k).mean() for k in range(3)])
                    gw = np.linalg.solve(g.affine[:3, :3].T, gr)          # world gradient = A^-T grad_vox
                    if np.linalg.norm(gw) > 0:
                        cos2 = round(float((gw / np.linalg.norm(gw) @ snorm) ** 2), 3)
            lobe, region = None, None
            if st["seg"] is not None:
                code = territory(fp, st["seg"], g)
                if code:
                    k = code % 1000; lobe = LOBE.get(k); region = DK.get(k)
            per.append(dict(study=s, missed_id=m["missed_id"], mark_type=m["shape"], stage=stage, outside_zone_sub=sub,
                            distance_to_zone_mm=dz, bit_fractions=fr,
                            slice_thickness_mm=round(thick, 2), slice_class="thin (<= 1.5 mm)" if thick <= 1.5 else ("medium (1.5-2.5 mm)" if thick <= 2.5 else "thick (> 2.5 mm)"),
                            pial_normal_cos2_to_slice_normal=cos2,
                            orientation="surface near-parallel to the slice plane (cos2 >= 0.75)" if cos2 is not None and cos2 >= 0.75 else
                                        ("surface oblique / perpendicular (cos2 < 0.75)" if cos2 is not None else None),
                            lobe=lobe, region=region, source=src,
                            lesion=next((li + 1 for li, gl in enumerate(st["lesions"]) if any(st["marks"][i]["missed_id"] == m["missed_id"] for i in gl)), None)))
    ok = [p for p in per if not str(p["stage"]).startswith("blocked")]
    by_stage = Counter(p["stage"] for p in ok)
    les = {}
    for p in ok:
        les.setdefault((p["study"], p["lesion"]), []).append(p["stage"])
    order = ["outside the search zone", "not dark enough (no zone voxel with z < -2)", "no ridge (no dark zone voxel above the weak ridge percentile)",
             "weak component without a strong seed (hysteresis)", "seeded component, not kept (hemisphere split)",
             "seed kept at generation, object dropped by a hard gate (G0 / G4)"]
    les_stage = Counter(max(v, key=lambda x: order.index(x) if x in order else -1) for v in les.values())   # the furthest stage any mark reached
    strata = {k: {v: dict(Counter(p["stage"] for p in ok if str(p.get(k)) == v)) for v in sorted({str(p.get(k)) for p in ok})} for k in ("slice_class", "orientation", "lobe", "mark_type")}
    oz = [p["distance_to_zone_mm"] for p in ok if p["distance_to_zone_mm"] is not None]
    return dict(n_marks=len(per), n_marks_evaluated=len(ok), n_lesions=len(les), by_stage_marks=dict(by_stage), by_stage_lesions=dict(les_stage),
                outside_zone=dict(n=len(oz), distance_mm_median=float(np.median(oz)) if oz else None, distance_mm_range=[min(oz), max(oz)] if oz else None,
                                  sub=dict(Counter(p["outside_zone_sub"] for p in ok if p["outside_zone_sub"]))),
                strata=strata, gen_record_matches_p1_clone=gen_check, per_mark=per,
                limits=["z and ridge values are not stored per voxel; the generation record gives the bits only (z < -2, z < threshold, ridge above "
                        "the weak / strong shell percentile) - a numeric z or percentile per mark needs a detector change and was not made",
                        "the stage is judged on the mark footprint dilated once (the matching neighbourhood)",
                        "lesion stage = the furthest generation stage any of its marks reached"])


# ------------------------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("budget", "lesions", "stages", "all"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project")); ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--local", default="")
    ap.add_argument("--pensieve", default="/Volumes/Percival/PERCIVAL_VAULT")
    ap.add_argument("--recon", default=os.path.join(ROOT, "..", "audit", "p0_results", "clone_mark_reconciliation.csv"))
    ap.add_argument("--scratch", default="")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base))
    for d in (a.out, a.local, a.cache, a.scratch):
        if d and os.path.abspath(os.path.expanduser(d)).startswith(B + os.sep):
            sys.exit("refusing: output / cache / scratch inside the project")
    a.scratch = a.scratch or os.path.join(os.path.dirname(os.path.abspath(a.cache)), "p1_scratch")
    os.makedirs(a.out, exist_ok=True); os.makedirs(a.scratch, exist_ok=True)
    before = fingerprint(B)
    S, blocked = all_marks(a)
    res = {}
    head = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), reference=REFERENCE, studies=sorted(S), studies_blocked=blocked,
                arm_b_cache="P1 clone run (p1_clone_runs.py): CSS_KEEP_ALL=1 CSS_SOFT_GATES=1 + production flags + CSS_E12_INPUTS=1 + CSS_SOFT_RULES=1",
                data_status="all 117 exams are development data; no validation claim")
    if a.what in ("budget", "all"):
        res["soft_rule_budget_simulation.json"] = dict(head, **budget(a, S))
    if a.what in ("lesions", "all"):
        res["lesion_level_v1.json"] = dict(head, **lesions(a, S))
        adj = adjudication(a, S)
        res["lesion_level_v1.json"]["adjudication"] = dict(n=len(adj), study_029=sum(1 for x in adj if x["study"] == "Study-029"),
                                                           microbleed_conflicts=sum(1 for x in adj if x["microbleed"]),
                                                           list="Mac-local only (reader files are not named); no relabelling")
        if a.local:
            os.makedirs(a.local, exist_ok=True)
            with open(os.path.join(a.local, "adjudication_list.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["study", "missed_id", "candidate", "calls_not_cSS", "microbleed", "conflict"]); w.writeheader()
                for x in adj: w.writerow({k: x[k] for k in w.fieldnames})
    if a.what in ("stages", "all"):
        res["not_generated_stages.json"] = dict(head, **stages(a, S))
    after = fingerprint(B)
    ch = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    for k in res:
        res[k]["live_fingerprint"] = dict(files=len(before), changed=len(ch))
    if ch:
        print("LIVE FILES CHANGED - nothing written"); return 6
    for k, v in res.items():
        with open(os.path.join(a.out, k), "w") as f:
            json.dump(v, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
        print("wrote", k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
