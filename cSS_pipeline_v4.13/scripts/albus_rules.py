"""albus_rules.py - independent, pure re-implementation of the ALBUS exclusion cascade (P0.3).

It reproduces scripts/detect_css.py exclusion() / exclusion_v4() at the production commit 0722a2c (lines 1137-1215)
WITHOUT importing or changing detect_css.py:

* the same rule order, the same first-match cascade, the same rule ids + versions (rule_version column) and the same
  reason texts;
* every rule is also a separate pure predicate, so a row can be evaluated against ALL rules (explicit evaluation) and
  against modified rule sets (counterfactual evaluation: rules disabled, only some rules active, groups removed).

Inputs are one object's recorded measurements (a row of review/<ID>_candidates.csv or review/<ID>_excluded.csv) plus a
study-level Context (T1 anatomy, skull-base coverage, active switches) recovered from review/<ID>_manifest.json and
review/<ID>_qc.json.

Known unobservable input: E12 tests the in-memory flag `_band` (first-pass object > E12_MM3), which the detector does
NOT write to any CSV. A row without `_band` gives E12 = None (unknown). Callers choose how to treat it (see first_match
`unknown=`). Recording `_band` in the detector output is a P1 recommendation; detect_css.py is not changed in P0.

Read-only, numpy only, no file writes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

MODULE_VERSION = "albus-rules/1.0 (parity target: detect_css.py v4.18 @ 0722a2c)"
RULESET = "v4.18"
RULESET_D5 = "v4.19"                       # P1 owner decision D5: shown rows of lists written with CSS_E12_INPUTS=1
READABLE_RULESETS = (RULESET, RULESET_D5)  # both read as "shown"; v4.18 lists are never rewritten

# ---- constants (each one is checked against detect_css.py by tests/test_albus_rules.py, by AST, without running it)
MIN_EXTENT_MM = 6.0
MIN_EDGE_SD = 0.75
E12_MM3 = 3000.0
E13_FRAC_V533 = 0.5
E14_EDGE_MM = 8.0
E15_SKULL = 0.70
E16_FRAC = 0.3
E17_FRAC, E17_CTX = 0.6, 0.4
V53_OUT_MM = 1.0
E18_EDGE = 1.5
E19_DARK = 4.5
E19_SKULL = 0.3
E20_VOL = 1000.0
E21_CTX = 0.33
E22_PLANE_MM, E22_COS, E22_EXT_MM = 8.0, 0.9, 25.0
E24_FRAC = 0.2
E25_FRAC, E25_REACH_MM = 0.3, 3.0
ZONE2_FRAC = 0.0          # detect_css default (CSS_ZONE2_FRAC unset) -> E26 inert
SYLV_FRAC = 0.2           # detect_css default (CSS_SYLV_FRAC unset)
STRUCT_BALL_CTX, STRUCT_TUBE_CONT, STRUCT_TUBE_COS = 0.3, 3.0, 0.5
OFF_CTX_FRAC, OFF_PIAL_MM = 0.30, 0.30
VES_EXCL_WM_MM = 4.0
VES_EXCL_AXIS = 0.5
MIMIC_CALC_EXCL, MIMIC_MB_EXCL = 0.7, 0.5

# rule id -> version tag exactly as written by detect_css.py into rule_version
RULE_VERSION = {"E1": "v4.9.2", "E2": "v4.9.2", "E3": "v4.9.2", "E4": "v4.8", "E15": "v5.3.3", "E12": "v5.3.1", "E16": "v5.3.1",
                "E17": "v5.3.2", "E20": "v5.3.3", "E19": "v5.3.3", "E21": "v5.3.3", "E18": "v5.3.3", "E26": "v5.8", "E27": "v5.8",
                "E28": "v5.9", "E29": "v5.9", "E25": "v5.7", "E13": "v5.3", "E22": "v5.3.4", "E24": "v5.7", "E14": "v5.3",
                "E5": "v4.8", "E6": "v4.11", "E7": "v4.12", "E8": "v4.17", "E9": "v4.8", "E10": "v5.0", "E11": "v5.0", "E30": "v5.10"}
# production evaluation order (exclusion_v4, then E30 in exclusion())
ORDER_PRE = ["E1", "E2", "E3", "E4"]
ORDER_V53 = ["E15", "E12", "E16", "E17", "E20", "E19", "E21", "E18", "E26", "E27", "E28", "E29", "E25", "E13", "E22", "E24", "E14"]
ORDER_POST = ["E5", "E6", "E7", "E8", "E9", "E10", "E11"]
ORDER = ORDER_PRE + ORDER_V53 + ORDER_POST + ["E30"]

# rule groups used by the counterfactual experiment (Phase 2 blueprint section D.3, arm D_g)
GROUPS = {
    "definitional_anatomical": ["E1", "E2", "E16"],
    "size": ["E4"],
    "extracerebral": ["E12", "E15", "E17", "E19", "E20", "E21"],
    "midline": ["E13", "E22", "E25"],
    "skull_base": ["E3", "E8", "E14", "E24"],
    "vascular": ["E5", "E6", "E7"],
    "faint": ["E9", "E18"],
    "sylvian": ["E27"],
    "zone": ["E26"],
    "structure_opt_in": ["E28", "E29"],
    "mimic_opt_in": ["E10", "E11"],
    "learned": ["E30"],
}
# where each rule's threshold came from (detect_css.py comments; Phase 2 blueprint table D.2)
THRESHOLD_ORIGIN = {
    "E1": "v4.9.2 / P006 (definitional: supratentorial)", "E2": "v4.9.2 / P006", "E3": "v4.9.2 / P006", "E4": "v4.8 / P006",
    "E5": "v4.8 / P006", "E6": "v4.11 / P006", "E7": "v4.12 / P006 + P011", "E8": "v4.17", "E9": "v4.8 / P006",
    "E10": "v5.0 (not validated)", "E11": "v5.0 (not validated)", "E30": "fit_confidence.py (M02-M11)",
}
for _r in ("E12", "E13", "E14", "E15", "E16", "E17", "E18", "E19", "E20", "E21", "E22", "E24", "E25", "E26", "E27"):
    THRESHOLD_ORIGIN[_r] = "M02-M11 (10 patients, one non-expert reader)"
THRESHOLD_ORIGIN["E28"] = THRESHOLD_ORIGIN["E29"] = "provisional (opt-in CSS_STRUCT, off)"


@dataclass(frozen=True)
class Context:
    """study-level inputs of the cascade (detect_css.py module globals)"""
    t1_anat: bool
    full_bottom: bool
    v53: bool                      # CSS_V53=1 AND T1 anatomy (detect_css.py:271-274)
    zone2: bool = False            # CSS_ZONE2=1
    struct: bool = False           # CSS_STRUCT=1
    use_mimic: bool = False        # CSS_USE_MIMIC=1
    e22_pieces: bool | None = None  # CSS_E22_PIECES (default ON with V53)
    keep_all: bool = False         # CSS_KEEP_ALL=1
    conf: bool = False             # CSS_CONF=1
    conf_cut_ok: bool = False      # model present AND (cut_method == lopo_min OR CSS_CONF_ALLOW_OPTIMISTIC=1)
    conf_cut_pct: float | None = None
    zone2_frac_thr: float = ZONE2_FRAC
    sylv_frac_thr: float = SYLV_FRAC
    notes: tuple = field(default_factory=tuple)

    @property
    def e22_piece_mode(self) -> bool:
        return bool(self.v53) if self.e22_pieces is None else bool(self.v53 and self.e22_pieces)


def context_from_records(manifest: dict, qc: dict | None) -> Context:
    """rebuild the Context of the run that wrote the lists, from review/<ID>_manifest.json (detect) + review/<ID>_qc.json"""
    det = (manifest or {}).get("detect") or {}
    par = det.get("parameters") or {}
    sw = par.get("switches") or {}
    conf = par.get("confidence") or {}
    anat = (qc or {}).get("anatomy") or det.get("anatomy") or ""
    t1 = str(anat).upper().startswith("T1")
    fb = (qc or {}).get("coverage_includes_skull_base")
    notes = []
    if fb is None:
        notes.append("coverage_includes_skull_base not recorded -> full_bottom unknown (treated False)")
    zf = sw.get("CSS_ZONE2_FRAC")
    sf = sw.get("CSS_SYLV_FRAC")
    e22 = sw.get("CSS_E22_PIECES")
    return Context(t1_anat=t1, full_bottom=bool(fb), v53=bool(par.get("v53")), zone2=sw.get("CSS_ZONE2") == "1",
                   struct=sw.get("CSS_STRUCT") == "1", use_mimic=bool(par.get("use_mimic")) or sw.get("CSS_USE_MIMIC") == "1",
                   e22_pieces=None if e22 in (None, "") else e22 != "0", keep_all=bool(par.get("keep_all")),
                   conf=sw.get("CSS_CONF") == "1", conf_cut_ok=bool(conf.get("exclusion_applied")),
                   conf_cut_pct=conf.get("cut_pct"),
                   zone2_frac_thr=float(zf) if zf not in (None, "") else ZONE2_FRAC,
                   sylv_frac_thr=float(sf) if sf not in (None, "") else SYLV_FRAC, notes=tuple(notes))


# ---- value helpers (CSV strings or in-memory values)
def num(v) -> float:
    if v is None:
        return math.nan
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "none", "null"):
        return math.nan
    if s.lower() == "true":
        return 1.0
    if s.lower() == "false":
        return 0.0
    try:
        return float(s)
    except ValueError:
        return math.nan


def fin(x) -> bool:
    return isinstance(x, float) and math.isfinite(x)


def truthy(v) -> bool:
    """Python truthiness of the detector's in-memory value (bool / 0-1 int / NaN is truthy in Python!)"""
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("", "false", "0", "0.0"):
            return False
        if s in ("nan",):
            return True          # float('nan') is truthy - same as the detector
        return True
    return bool(v)


def band_value(row):
    """E12 input: True / False when recorded (`_band` or `band`), else None (unknown)"""
    for k in ("_band", "band"):
        if k in row and str(row[k]).strip() != "":
            return truthy(row[k])
    return None


def _g(row, k):
    return num(row.get(k))


# ---- predicates: rule -> bool (fires) | None (input unobservable). Each mirrors one `if` of exclusion_v4.
def predicates(row: dict, ctx: Context) -> dict:
    """explicit evaluation: every rule's condition on this object, irrespective of order. Rules that are not active in the
    study's context (switch off / no T1) are reported as False with the reason in active_rules()."""
    g = lambda k: _g(row, k)
    tram, tub = g("tram_frac"), g("tube_ratio")
    p = {}
    p["E1"] = truthy(row.get("infratentorial")) or g("infra_frac") >= (0.3 if ctx.t1_anat else 0.5)
    p["E2"] = ctx.t1_anat and g("basal_frac") >= 0.3
    p["E3"] = ctx.t1_anat and ctx.full_bottom and g("rel_height") < 0.2
    p["E4"] = g("extent_mm") < MIN_EXTENT_MM
    p["E15"] = g("skull_frac") >= E15_SKULL and g("pial_dist_mm") > 0
    b = band_value(row)
    p["E12"] = None if b is None else bool(b)
    p["E16"] = g("vent_frac") >= E16_FRAC
    p["E17"] = g("out_frac") >= E17_FRAC and g("cortex_frac") < E17_CTX and not (fin(tram) and tram >= 0.2)
    p["E20"] = g("volume_mm3") > E20_VOL and g("skull_frac") >= E19_SKULL
    p["E19"] = g("darkness_z") > E19_DARK and g("skull_frac") >= E19_SKULL
    p["E21"] = g("cortex_frac") < E21_CTX and g("skull_frac") >= E19_SKULL
    ec = g("edge_contrast")
    p["E18"] = fin(ec) and ec < E18_EDGE
    p["E26"] = ctx.zone2 and g("zone2_frac") < ctx.zone2_frac_thr
    p["E27"] = ctx.zone2 and g("sylvian_frac") >= ctx.sylv_frac_thr
    sc = str(row.get("struct_cls") or "")
    sctx, scos = g("struct_ctx_frac"), g("struct_surf_cos")
    p["E28"] = ctx.struct and sc == "BALL" and fin(sctx) and sctx <= STRUCT_BALL_CTX
    p["E29"] = ctx.struct and sc == "TUBE" and g("struct_cont") >= STRUCT_TUBE_CONT and fin(scos) and scos >= STRUCT_TUBE_COS
    p["E25"] = g("dual_contact_frac") >= E25_FRAC
    p["E13"] = g("midline_frac") >= E13_FRAC_V533
    if ctx.e22_piece_mode:
        p["E22"] = g("piece_sheet") == 1
    else:
        pd_ = g("plane_dist_mm")
        p["E22"] = fin(pd_) and pd_ <= E22_PLANE_MM and g("cos_plane") >= E22_COS and g("ext_major_mm") >= E22_EXT_MM
    p["E24"] = g("skullbase_frac") >= E24_FRAC
    reg = row.get("region")
    reg = "" if reg is None or (isinstance(reg, float) and math.isnan(reg)) else str(reg)
    p["E14"] = "orbitofrontal" in reg and g("mask_edge_mm") < E14_EDGE_MM
    p["E5"] = g("pial_dist_mm") > 0.5 and fin(tub) and tub > 0.45 and not (fin(tram) and tram >= 0.2)
    p["E6"] = g("vessel_wm_mm") >= VES_EXCL_WM_MM and g("axis_normal") >= VES_EXCL_AXIS and not (fin(tram) and tram >= 0.4)
    p["E7"] = ctx.t1_anat and g("cortex_frac") < OFF_CTX_FRAC and g("pial_dist_mm") > OFF_PIAL_MM and not (fin(tram) and tram >= 0.2)
    p["E8"] = ctx.t1_anat and ctx.full_bottom and truthy(row.get("artifact_zone")) and g("rel_height") < 0.4
    p["E9"] = fin(ec) and ec < MIN_EDGE_SD
    p["E10"] = ctx.use_mimic and str(row.get("mimic_class") or "") == "calcification" and g("mimic_score") >= MIMIC_CALC_EXCL
    p["E11"] = ctx.use_mimic and str(row.get("mimic_class") or "") == "mb_cluster" and g("mimic_score") >= MIMIC_MB_EXCL
    cp = g("confidence_pct")
    p["E30"] = bool(ctx.conf and ctx.conf_cut_ok and fin(cp) and ctx.conf_cut_pct is not None and cp < float(ctx.conf_cut_pct))
    return {k: (None if v is None else bool(v)) for k, v in p.items()}


def active_rules(ctx: Context) -> list:
    """the rules production can apply in this context, in production order"""
    if ctx.keep_all:
        return []
    out = list(ORDER_PRE)
    if ctx.v53:
        out += [r for r in ORDER_V53 if not (r in ("E26", "E27") and not ctx.zone2) and not (r in ("E28", "E29") and not ctx.struct)]
    out += [r for r in ORDER_POST if not (r in ("E10", "E11") and not ctx.use_mimic)]
    if ctx.conf and ctx.conf_cut_ok:
        out.append("E30")
    return out


def first_match(row: dict, ctx: Context, disabled=(), only=None, unknown: str = "false", preds: dict | None = None) -> str:
    """first-match cascade -> rule id ('' = kept).
    disabled: rules switched off (counterfactual "remove rule r"); only: if given, the ONLY rules applied ("rule r alone").
    unknown: how an unobservable predicate (E12 without `_band`) is treated: 'false' | 'true' | 'raise' | 'mark' (returns 'E12?')."""
    P = preds if preds is not None else predicates(row, ctx)
    dis = set(disabled or ())
    keep = None if only is None else set(only)
    for r in active_rules(ctx):
        if r in dis or (keep is not None and r not in keep):
            continue
        v = P.get(r)
        if v is None:
            if unknown == "true":
                return r
            if unknown == "raise":
                raise ValueError(f"{r}: input not observable for this row")
            if unknown == "mark":
                return r + "?"
            continue
        if v:
            return r
    return ""


def rule_version(rule: str) -> str:
    return f"{rule}@{RULE_VERSION[rule]}" if rule else ""


def reason_text(rule: str, row: dict, ctx: Context) -> str:
    """the exact reason string detect_css.py writes (excluded.csv column `reason`)"""
    g = lambda k: _g(row, k)
    if rule == "E1":
        return "infratentorial / tentorial interface (cerebellum, brainstem) - not cSS by definition"
    if rule == "E2":
        return "basal cisterns (circle of Willis / basal veins next to brainstem, mesial temporal lobe)"
    if rule == "E3":
        return "skull base (lowest 20 % of the cerebrum)"
    if rule == "E4":
        return f"speck (<{MIN_EXTENT_MM:g} mm)"
    if rule == "E15":
        return "skull band: outside the cortex and dark all the way out to the brain-mask edge (inner skull / dura)"
    if rule == "E12":
        return f"extent: one connected object larger than any cSS focus (> {E12_MM3:g} mm3) - band artifact"
    if rule == "E16":
        return "ventricle / choroid plexus (within 3 mm of a ventricle label)"
    if rule == "E17":
        return f"outside the cortex: most of it lies > {V53_OUT_MM:g} mm outside the brain surface (skull / dura band)"
    if rule == "E20":
        return f"skull-backed and larger than any cSS focus read (> {E20_VOL:g} mm3)"
    if rule == "E19":
        return f"skull-backed and darker than any cSS read (> {E19_DARK:g} SD): skull / air-bone signal void"
    if rule == "E21":
        return f"skull-backed and off the cortex (cortex share < {E21_CTX:g})"
    if rule == "E18":
        return f"ill-defined (edge contrast < {E18_EDGE:g} SD)"
    if rule == "E26":
        return f"outside cortex and sulci: only {100 * g('zone2_frac'):.0f} % in cortex or sulcal CSF (convexity CSF / dura / skull / fissure)"
    if rule == "E27":
        return f"Sylvian fissure: {100 * g('sylvian_frac'):.0f} % between insula and operculum (middle cerebral artery branches / Sylvian veins)"
    if rule == "E28":
        return f"compact 3-D ball ({g('struct_s1_mm'):.0f} mm) outside the cortex: microbleed / bubble-like"
    if rule == "E29":
        return f"round 3-D tube that runs on {g('struct_cont'):.1f}x beyond the object and leaves the surface: vessel"
    if rule == "E25":
        return (f"interhemispheric fissure: left and right cortex both within {E25_REACH_MM:g} mm of {100 * g('dual_contact_frac'):.0f} % "
                f"of the object (between the hemispheres: falx / sinus / fissure vessels)")
    if rule == "E13":
        return "midline: in the interhemispheric fissure (falx / sagittal sinus / midline veins)"
    if rule == "E22":
        return (f"midline sheet: a flat sheet {g('ext_major_mm'):.0f} mm long lying in the mid-sagittal plane "
                f"({g('plane_dist_mm'):.1f} mm from it) - falx / sagittal sinus / fissure veins")
    if rule == "E24":
        return (f"skull-base cortex zone: {100 * g('skullbase_frac'):.0f} % of the object lies on orbitofrontal / frontal pole / "
                f"temporal pole cortex (air-bone susceptibility surface)")
    if rule == "E14":
        return "orbitofrontal air-bone susceptibility zone"
    if rule == "E5":
        return "vein: tubular, in the middle of the sulcal CSF"
    if rule == "E6":
        return "vessel: continues as a tube into the white matter, runs perpendicular to the cortex"
    if rule == "E7":
        return "off the cortex: lies in the sulcal CSF without touching the cortex (vein)"
    if rule == "E8":
        return "skull-base susceptibility artifact zone"
    if rule == "E9":
        return "faint / ill-defined (normal dark cortex)"
    if rule == "E10":
        return "calcification: diamagnetic on the phase (" + str(row.get("mimic_reason") or "").split(";")[0] + ")"
    if rule == "E11":
        return f"cluster of microbleeds ({int(g('mb_cluster_n'))} compact parenchymal blobs), not a band"
    if rule == "E30":
        return f"low confidence ({g('confidence_pct'):.0f} % < {float(ctx.conf_cut_pct):.0f} %): {row.get('confidence_why') or ''}"
    return ""


def evaluate(row: dict, ctx: Context, unknown: str = "false") -> dict:
    """explicit + cascade evaluation of one object -> dict(first=rule, rule_version, reason, fired=[all rules that fire], unknown=[...])"""
    P = predicates(row, ctx)
    act = active_rules(ctx)
    r = first_match(row, ctx, unknown=unknown, preds=P)
    return dict(first=r, rule_version=rule_version(r), reason=reason_text(r, row, ctx) if r else "",
                fired=[k for k in act if P.get(k)], unknown=[k for k in act if P.get(k) is None])


# ---- P1 WP3: rule margins (soft rules). Signed distance of each rule input to its threshold, in the input's units:
# > 0 = on the side where that condition fires, < 0 = on the safe side, NaN = input not recorded. A rule fires when ALL of
# its conditions fire (for E22 in piece mode the predicate is piece_sheet == 1; its merged-object margins are recorded as
# a description only). Recorded only - nothing here decides.
SOFT_HARD = ("E1", "E16")          # hard set with CSS_SOFT_RULES=1 (plus generation gates G0 / G4 and registration failure,
                                   # which are not exclusion rules and are unchanged)
MARGIN_SPEC = [
    ("E1", "infra_frac", ">=", None), ("E2", "basal_frac", ">=", 0.3), ("E3", "rel_height", "<", 0.2),
    ("E4", "extent_mm", "<", MIN_EXTENT_MM), ("E15", "skull_frac", ">=", E15_SKULL), ("E15", "pial_dist_mm", ">", 0.0),
    ("E12", "e12_first_pass_mm3", ">", E12_MM3), ("E16", "vent_frac", ">=", E16_FRAC),
    ("E17", "out_frac", ">=", E17_FRAC), ("E17", "cortex_frac", "<", E17_CTX), ("E17", "tram_frac", "<", 0.2),
    ("E20", "volume_mm3", ">", E20_VOL), ("E20", "skull_frac", ">=", E19_SKULL),
    ("E19", "darkness_z", ">", E19_DARK), ("E19", "skull_frac", ">=", E19_SKULL),
    ("E21", "cortex_frac", "<", E21_CTX), ("E21", "skull_frac", ">=", E19_SKULL),
    ("E18", "edge_contrast", "<", E18_EDGE), ("E25", "dual_contact_frac", ">=", E25_FRAC),
    ("E13", "midline_frac", ">=", E13_FRAC_V533),
    ("E22", "plane_dist_mm", "<=", E22_PLANE_MM), ("E22", "cos_plane", ">=", E22_COS), ("E22", "ext_major_mm", ">=", E22_EXT_MM),
    ("E24", "skullbase_frac", ">=", E24_FRAC), ("E14", "mask_edge_mm", "<", E14_EDGE_MM),
    ("E5", "pial_dist_mm", ">", 0.5), ("E5", "tube_ratio", ">", 0.45), ("E5", "tram_frac", "<", 0.2),
    ("E6", "vessel_wm_mm", ">=", VES_EXCL_WM_MM), ("E6", "axis_normal", ">=", VES_EXCL_AXIS), ("E6", "tram_frac", "<", 0.4),
    ("E7", "cortex_frac", "<", OFF_CTX_FRAC), ("E7", "pial_dist_mm", ">", OFF_PIAL_MM), ("E7", "tram_frac", "<", 0.2),
    ("E8", "rel_height", "<", 0.4), ("E9", "edge_contrast", "<", MIN_EDGE_SD),
]
MARGIN_COLS = [f"rm_{r}_{f}" for r, f, _, _ in MARGIN_SPEC]
SOFT_COLS = ["rule_flags", "soft_rule_first"] + MARGIN_COLS


def margins(row: dict, ctx: Context) -> dict:
    out = {}
    for r, f, op, thr in MARGIN_SPEC:
        t = (0.3 if ctx.t1_anat else 0.5) if thr is None else thr
        v = _g(row, f)
        m = (v - t) if op in (">", ">=") else (t - v)
        out[f"rm_{r}_{f}"] = round(m, 4) if fin(m) else math.nan
    return out


def rule_flags(row: dict, ctx: Context, preds: dict | None = None) -> list:
    """every active rule whose condition fires on this object, in production order (not only the first match)"""
    P = preds if preds is not None else predicates(row, ctx)
    c = Context(**{**ctx.__dict__, "keep_all": False})
    return [r for r in active_rules(c) if P.get(r)]
