#!/usr/bin/env python
"""final_m2_groups.py - FINAL JOB part M2 / M4 (2026-12-09): the measured values at every lesion the current defaults (BASE) do not show,
grouped in plain language, with and without Study-027, per lesion and per patient, by lesion source (free-read / marked), and by protocol
(field strength x slice thickness) to see whether a darkness loss clusters in one protocol (the job: a protocol-stratified threshold only
if M2 shows such a cluster).

usage: final_m2_groups.py --out ~/PERCIVAL_FINAL/m_out        -> --out/final_m2_groups.json (+ printed table)

Groups (first match wins; numbers are the detector's own: z = darkness against the 10 mm local cortex reference in scan-MAD units, the
strong threshold z_thr = -2.5 and weak Z_LOW = -2.0, ridge percentiles 85 / 80 of the pial shell):
  G1 "deep in white matter (> 5 mm under the cortex surface)"         pial_sd median < -5 and wm_deep share >= 0.5 -> mark placement / not cSS?
  G2 "outside the brain mask or in the skull-strip rim"               outside_brain + rim share >= 0.5
  G3 "white matter just under the cortex (within 5 mm)"               wm_deep share >= 0.5 (and not G1)                    -> D-ZONE ZWM6
  G4 "not dark at all (darkest 5 % above z -2)"                       z_p5 > -2.0                                          -> not findable by darkness
  G5 "dark against its own surroundings, not against the 10 mm ref"   z_p5 > -2.5 and ring_z_min < -2.5                    -> D-DARK DLOC
  G6 "dark, but no line-shaped ridge"                                 z_p5 <= -2.5 and sato_max_pct < 85                   -> D-SEED
  G7 "faint (between weak and strong darkness)"                       -2.5 < z_p5 <= -2.0                                  -> D-DARK DSCALE
  G8 "dark and ridge-like but lost later (gate / rule / split)"       the rest, by bucket
Each lesion also records the surface orientation against the slices (thick slices + a surface parallel to them is the DSURF target).
Development data, not a validation result; the free-read reference is a single reader."""
import argparse
import glob
import json
import os
from collections import Counter, defaultdict

GROUPS = [
    ("G1", "deep in white matter (more than 5 mm under the cortex surface)"),
    ("G2", "outside the brain mask or in the skull-strip rim"),
    ("G3", "white matter just under the cortex (within 5 mm)"),
    ("G4", "not dark at all (darkest 5 % brighter than z -2)"),
    ("G5", "dark against its own surroundings, not against the 10 mm cortex reference"),
    ("G6", "dark enough, but no line-shaped ridge"),
    ("G7", "faint (between the weak and the strong darkness threshold)"),
    ("G8", "dark and ridge-like, lost at a later step (gate / rule / split / seed)"),
    ("G0", "no measurement (outline not evaluable or no dump)"),
]
TARGET = dict(G3="D-ZONE ZWM6", G2="D-ZONE ZRIM2 (rim part only)", G5="D-DARK DLOC", G6="D-SEED DSURF (thick slices) / none", G7="D-DARK DSCALE",
              G1="none (check marks in the gallery)", G4="none (not findable by darkness)", G8="see bucket (D1 soft gates for gate losses)", G0="none")


def g(d, *k, default=None):
    for x in k:
        if not isinstance(d, dict) or x not in d or d[x] is None:
            return default
        d = d[x]
    return d


def group_of(m):
    if not m or m.get("z_p5") is None:
        return "G0"
    wm = g(m, "share", "wm_deep", default=0); psd = g(m, "pial_sd", "median", default=0)
    if wm >= 0.5 and psd < -5:
        return "G1"
    if g(m, "share", "outside_brain", default=0) + g(m, "share", "rim", default=0) >= 0.5:
        return "G2"
    if wm >= 0.5:
        return "G3"
    zp5 = m["z_p5"]
    if zp5 > -2.0:
        return "G4"
    if zp5 > -2.5 and (m.get("ring_z_min") is not None and m["ring_z_min"] < -2.5):
        return "G5"
    if zp5 <= -2.5 and (m.get("sato_max_pct") is not None and m["sato_max_pct"] < 85):
        return "G6"
    if zp5 > -2.5:
        return "G7"
    return "G8"


def protocol(acq):
    f = acq.get("field_T"); s = acq.get("slice_mm")
    thick = "thick (> 2 x in-plane)" if (s and acq.get("inplane_mm") and s > 2 * acq["inplane_mm"]) else "thin"
    return f"{f} T, {s} mm slices, {thick}"


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    O = os.path.abspath(os.path.expanduser(a.out))
    per = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(O, "per", "*.json")))]
    rows = []
    for r in per:
        for x in r.get("lesions", []):
            f = (x.get("fate") or {}).get("BASE") or {}
            if f.get("cls") in ("shown", None):
                continue
            m = x.get("m2")
            rows.append(dict(study=r["study"], source=x["source"], bucket=f.get("bucket"), group=group_of(m), protocol=protocol(r.get("acquisition") or {}),
                             orientation=(m or {}).get("surface_orientation"), lobe=x.get("lobe"), five_class=x.get("five_class")))
    out = dict(tool="final_m2_groups/1.0", label="development data, lesions NOT shown under the current defaults (BASE); single-reader free-read reference",
               groups=dict(GROUPS), target=TARGET, tables={})
    for keep_name, keep in (("all", lambda s: True), ("excluding_Study-027", lambda s: s != "Study-027")):
        for src in ("free_read", "marked", "both"):
            R = [x for x in rows if keep(x["study"]) and (src == "both" or x["source"] == src)]
            pats = defaultdict(set)
            for x in R:
                pats[x["group"]].add(x["study"])
            c = Counter(x["group"] for x in R)
            bybucket = defaultdict(Counter)
            for x in R:
                bybucket[x["group"]][x["bucket"]] += 1
            prot = defaultdict(Counter)
            for x in R:
                prot[x["protocol"]][x["group"]] += 1
            orient = defaultdict(Counter)
            for x in R:
                orient[x["group"]][x["orientation"] or "not measured"] += 1
            out["tables"][f"{src}/{keep_name}"] = dict(
                lesions_not_shown=len(R), patients=len({x["study"] for x in R}),
                by_group={k: dict(name=n, lesions=c.get(k, 0), patients=len(pats.get(k, ())), buckets=dict(bybucket.get(k, {})), orientation=dict(orient.get(k, {})))
                          for k, n in GROUPS if c.get(k)},
                by_protocol={p: dict(v) for p, v in sorted(prot.items())})
    json.dump(out, open(os.path.join(O, "final_m2_groups.json"), "w"), indent=1)
    t = out["tables"]["both/all"]; t2 = out["tables"]["both/excluding_Study-027"]
    print(f"lesions not shown: {t['lesions_not_shown']} in {t['patients']} patients (without Study-027: {t2['lesions_not_shown']} in {t2['patients']})")
    for k, n in GROUPS:
        if k in t["by_group"]:
            v = t["by_group"][k]; v2 = t2["by_group"].get(k, dict(lesions=0, patients=0))
            print(f"{k} {n}: {v['lesions']} lesions / {v['patients']} patients (w/o 027: {v2['lesions']} / {v2['patients']}) -> {TARGET[k]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
