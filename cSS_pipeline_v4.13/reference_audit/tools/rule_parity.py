"""rule_parity.py - P0.3 acceptance: does scripts/albus_rules.py reproduce production's first-match exclusion on real lists?

READ-ONLY. For every study with review/<ID>_manifest.json + <ID>_candidates.csv + <ID>_excluded.csv in CSS_BASE:
  * rebuild the study Context from the manifest (detect > parameters) and review/<ID>_qc.json;
  * kept rows (candidates.csv): albus_rules.first_match must be '' (no rule fires in production order);
  * excluded rows (excluded.csv): first_match must equal the rule id of the recorded rule_version, and the reason text must
    equal the recorded `reason`;
  * the module constants must equal the manifest's frozen_rules.

E12 (`_band`) is not recorded. Treatment (stated in the output): for rows recorded as E12 the band flag is taken as True,
otherwise False. So E12 rows test only that no EARLIER rule fires (order consistency); every other rule is tested on its
own recorded inputs.

Usage:  python reference_audit/tools/rule_parity.py [--base ~/Percival_project] [--out DIR] [--studies Study-001,...]
Writes only into --out (default: none -> prints the summary). Prints study codes only.
"""
import argparse
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "scripts")))
import albus_rules as AR  # noqa: E402

FROZEN_MAP = {"E12_MM3": "E12_MM3", "E13_FRAC_V533": "E13_FRAC_V533", "E14_EDGE_MM": "E14_EDGE_MM", "E15_SKULL": "E15_SKULL",
              "E16_FRAC": "E16_FRAC", "E17_FRAC": "E17_FRAC", "E17_CTX": "E17_CTX", "E18_EDGE": "E18_EDGE", "E19_DARK": "E19_DARK",
              "E19_SKULL": "E19_SKULL", "E20_VOL": "E20_VOL", "E21_CTX": "E21_CTX", "E22_PLANE_MM": "E22_PLANE_MM", "E22_COS": "E22_COS",
              "E22_EXT_MM": "E22_EXT_MM", "E24_FRAC": "E24_FRAC", "E25_FRAC": "E25_FRAC", "E25_REACH_MM": "E25_REACH_MM",
              "ZONE2_FRAC": "ZONE2_FRAC", "SYLV_FRAC": "SYLV_FRAC", "STRUCT_BALL_CTX": "STRUCT_BALL_CTX",
              "STRUCT_TUBE_CONT": "STRUCT_TUBE_CONT", "STRUCT_TUBE_COS": "STRUCT_TUBE_COS", "V53_OUT_MM": "V53_OUT_MM",
              "MIN_EXTENT_MM": "MIN_EXTENT_MM"}


def jread(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None


def rows(p):
    if not os.path.exists(p):
        return None
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def check_study(base, sid):
    rv = os.path.join(base, "review")
    man = jread(os.path.join(rv, f"{sid}_manifest.json"))
    qc = jread(os.path.join(rv, f"{sid}_qc.json"))
    kept, excl = rows(os.path.join(rv, f"{sid}_candidates.csv")), rows(os.path.join(rv, f"{sid}_excluded.csv"))
    out = dict(study=sid, n_kept=0, n_excl=0, ok_kept=0, ok_excl=0, ok_reason=0, mismatches=[], frozen_mismatch=[], e12_rows=0, notes=[])
    if man is None or kept is None or excl is None:
        out["notes"].append("missing manifest or lists")
        return out
    ctx = AR.context_from_records(man, qc)
    out["context"] = dict(t1_anat=ctx.t1_anat, full_bottom=ctx.full_bottom, v53=ctx.v53, zone2=ctx.zone2, conf_applied=ctx.conf_cut_ok)
    out["notes"] += list(ctx.notes)
    fr = ((man.get("detect") or {}).get("parameters") or {}).get("frozen_rules") or {}
    for k, attr in FROZEN_MAP.items():
        if k in fr and abs(float(fr[k]) - float(getattr(AR, attr))) > 1e-9:
            out["frozen_mismatch"].append(f"{k}: manifest {fr[k]} vs module {getattr(AR, attr)}")
    for r in kept:
        r = dict(r, _band="False")
        out["n_kept"] += 1
        got = AR.first_match(r, ctx)
        if got == "":
            out["ok_kept"] += 1
        else:
            out["mismatches"].append(dict(list="kept", id=r.get("cand_id"), production="", module=got))
    for r in excl:
        rec = str(r.get("rule_version") or "")
        rid = rec.split("@")[0]
        if rid == "E12":
            out["e12_rows"] += 1
        r = dict(r, _band="True" if rid == "E12" else "False")
        out["n_excl"] += 1
        got = AR.first_match(r, ctx)
        if AR.rule_version(got) == rec:
            out["ok_excl"] += 1
        else:
            out["mismatches"].append(dict(list="excluded", id=r.get("excl_id"), production=rec, module=AR.rule_version(got)))
        if got and AR.reason_text(got, r, ctx) == (r.get("reason") or ""):
            out["ok_reason"] += 1
        elif got:
            out["mismatches"].append(dict(list="excluded-reason", id=r.get("excl_id"), production=r.get("reason"),
                                          module=AR.reason_text(got, r, ctx)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--out", default="")
    ap.add_argument("--studies", default="")
    a = ap.parse_args(argv)
    rv = os.path.join(a.base, "review")
    ids = a.studies.split(",") if a.studies else sorted({os.path.basename(p)[:-len("_manifest.json")] for p in glob.glob(os.path.join(rv, "*_manifest.json"))})
    res = [check_study(a.base, s) for s in ids]
    tot = {k: sum(r[k] for r in res) for k in ("n_kept", "n_excl", "ok_kept", "ok_excl", "ok_reason", "e12_rows")}
    nmis = sum(len(r["mismatches"]) for r in res); nfr = sum(len(r["frozen_mismatch"]) for r in res)
    by_rule = {}
    for s in ids:
        for r in rows(os.path.join(rv, f"{s}_excluded.csv")) or []:
            k = str(r.get("rule_version") or "?"); by_rule[k] = by_rule.get(k, 0) + 1
    summary = dict(tool="rule_parity.py", module=AR.MODULE_VERSION, studies=len(ids), **tot, mismatches=nmis, frozen_mismatches=nfr,
                   parity_kept=(tot["ok_kept"] / tot["n_kept"]) if tot["n_kept"] else None,
                   parity_excluded=(tot["ok_excl"] / tot["n_excl"]) if tot["n_excl"] else None,
                   parity_reason_text=(tot["ok_reason"] / tot["n_excl"]) if tot["n_excl"] else None,
                   excluded_by_rule=dict(sorted(by_rule.items())),
                   contexts={k: sum(1 for r in res if (r.get("context") or {}).get(k)) for k in ("t1_anat", "full_bottom", "v53", "zone2", "conf_applied")},
                   e12_note="_band is not recorded; E12 rows verify only that no earlier rule fires")
    print(json.dumps(summary, indent=1))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "rule_parity_summary.json"), "w") as f:
            json.dump(summary, f, indent=1)
        with open(os.path.join(a.out, "rule_parity_per_study.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
    return 0 if nmis == 0 and nfr == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
