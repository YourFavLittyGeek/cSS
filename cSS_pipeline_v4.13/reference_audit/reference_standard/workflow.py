"""workflow.py - P0.6 reference-standard store + free-read worklist (no labels are created here).

Commands
  worklist  READ-ONLY. From the P0.2 recovery manifest (manifest_full.json, local) + review/radiologist_grades.csv it
            decides which of the 117 exams need an additional independent (Phase A) read and why. Writes to --out
            (must be outside the project):
              phaseA_plan.csv       study, tier, reasons, mri_access     (planning file - NEVER give it to the reader)
              phaseA_reader_list.txt study codes only, in a hash-shuffled order mixing all tiers (the reader's list)
              phaseA_plan_summary.json counts only
            No grade values are written; the plan states only "hemispheric discordance" without direction.
  validate  check one record file (JSON) against schema.py; prints flags. Read-only.
  submit    append a validated record to <base>/percival/reference_standard/records.jsonl (hash-chained, append-only).
            A second Phase A by the same reader for the same exam is refused unless --supersede <sha> --reason "...".
  status    per-study reference levels from the stored records (+ LEGACY in memory). Read-only.

Tiers (an exam's highest tier wins; see PROTOCOL.md):
  A1 required    hemispheric discordance between the expert's validation read and the radiologist grade
  A2 conditional final review saved before the missed-mark save fix with no marks recorded -> the missed-lesion search of
                 that read is possibly incomplete (needed only if the exam is used for missed-candidate / whole-scan work)
  A3 sample      deterministic stratified sample of the remaining concordant exams (miss-rate of candidate-assisted reading)
  -  not required for the current P0 uses (candidate-level classification keeps the existing calls)
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schema as S  # noqa: E402

SAMPLE_SEED = "percival-p0-phaseA-sample-v1"
SAMPLE_POS = 10
SAMPLE_NEG = 10
PRE_FIX = "possibly incomplete"


def _h(seed, s):
    return hashlib.sha256(f"{seed}|{s}".encode()).hexdigest()


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def plan(manifest, grades):
    """manifest: list of P0.2 manifest_full entries; grades: {study: {R, L}}. Returns list of plan rows (no grade values)."""
    rows = []
    for e in manifest:
        st = e["study"]
        fr = e.get("final_review") or {}
        g = grades.get(st) or {}
        reasons, tier = [], "-"
        disc, unk = [], []
        for h in S.HEMIS:
            ex, rad = _int(fr.get(f"{h}_score")), _int(g.get(h))
            if ex is None or rad is None:
                unk.append(h)
            elif (ex > 0) != (rad > 0):
                disc.append(h)
        if disc:
            tier = "A1"; reasons.append(f"hemispheric discordance expert vs radiologist ({len(disc)} hemisphere(s))")
        if unk:
            reasons.append(f"grade comparison not possible for {len(unk)} hemisphere(s) (missing value - not negative)")
            if tier == "-":
                tier = "A1"
        if PRE_FIX in str(e.get("missed_lesion_search", "")):
            reasons.append("missed-lesion search possibly incomplete (final review before the mark-save fix, no marks)")
            if tier == "-":
                tier = "A2"
        conc_pos = not disc and not unk and any((_int(fr.get(f"{h}_score")) or 0) > 0 for h in S.HEMIS)
        rows.append(dict(study=st, tier=tier, reasons="; ".join(reasons), stratum="pos" if conc_pos else "neg",
                         mri_access="ok" if str(e.get("mri_source", "")).startswith("available") else "not accessible on this Mac",
                         partition=e.get("partition") or "unknown",
                         independent_free_read=e.get("independent_free_read", "")))
    rest = [r for r in rows if r["tier"] == "-"]
    for strat, n in (("pos", SAMPLE_POS), ("neg", SAMPLE_NEG)):
        pool = sorted((r for r in rest if r["stratum"] == strat), key=lambda r: _h(SAMPLE_SEED, r["study"]))
        for r in pool[:n]:
            r["tier"] = "A3"
            r["reasons"] = f"deterministic {strat} sample of concordant exams (seed {SAMPLE_SEED})"
    return rows


def summary(rows):
    c = {}
    for r in rows:
        c[r["tier"]] = c.get(r["tier"], 0) + 1
    return dict(n_exams=len(rows), by_tier=c, n_required=c.get("A1", 0), n_conditional=c.get("A2", 0), n_sample=c.get("A3", 0),
                n_phaseA_core=c.get("A1", 0) + c.get("A3", 0), n_phaseA_if_whole_scan_use=c.get("A1", 0) + c.get("A2", 0) + c.get("A3", 0),
                n_required_mri_not_accessible=sum(1 for r in rows if r["tier"] != "-" and r["mri_access"] != "ok"),
                by_tier_partition={t: {p: sum(1 for r in rows if r["tier"] == t and r["partition"] == p) for p in ("development", "test", "unknown")}
                                   for t in ("A1", "A2", "A3", "-")},
                sample_seed=SAMPLE_SEED, sample_sizes=dict(pos=SAMPLE_POS, neg=SAMPLE_NEG),
                note="planning counts only; no grade values; the reader list is shuffled across tiers so the reader cannot infer why an exam is on it")


def reader_list(rows):
    return [r["study"] for r in sorted((r for r in rows if r["tier"] != "-"), key=lambda r: _h("reader-order", r["study"]))]


# ---------------- store ----------------
def _store(base):
    return os.path.join(base, "percival", "reference_standard", "records.jsonl")


def load(base):
    p = _store(base)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def a1_studies(plan_path):
    """study codes of tier A1 from the Mac-local phaseA_plan.csv (the tier itself is never shown to a reader)"""
    if not plan_path:
        return set()
    with open(plan_path, newline="") as f:
        return {r["study"] for r in csv.DictReader(f) if r.get("tier") == "A1"}


def submit(base, rec, supersede=None, reason="", plan_path=None):
    """plan_path: the Mac-local phaseA_plan.csv. When given, requires_reader_without_prior_read is SET HERE from it (A1), whatever
    the caller wrote, so a reader cannot clear it."""
    if plan_path is not None and rec.get("phase") == "A":
        rec = dict(rec, requires_reader_without_prior_read=rec.get("study") in a1_studies(plan_path))
    bad = verify_chain(base)                                # P2.2 item 5: never append to a broken or edited record chain
    if bad:
        raise S.RecordError("reference-standard record chain does not verify - nothing written: " + "; ".join(bad[:3]))
    flags = S.validate(rec)
    old = load(base)
    if rec["phase"] == "LEGACY":
        raise S.RecordError("LEGACY records are derived in memory and are never stored")
    same = [r for r in old if r.get("phase") == "A" == rec["phase"] and r.get("study") == rec["study"] and r.get("reader") == rec.get("reader")
            and not any(x.get("supersedes") == r.get("record_sha256") for x in old)]
    if same and supersede not in {r.get("record_sha256") for r in same}:
        raise S.RecordError("this reader already has a locked Phase A read of this exam (use --supersede <sha> with a reason)")
    if supersede:
        if not str(reason).strip():
            raise S.RecordError("superseding needs a reason")
        rec = dict(rec, supersedes=supersede, supersede_reason=reason)
    probe = S.check_sequence([r for r in old if r.get("study") == rec["study"] and r.get("phase") in ("A", "B")] +
                             ([dict(rec, record_sha256=S.canonical(rec))] if rec["phase"] in ("A", "B") else []))
    if probe:
        raise S.RecordError("; ".join(probe))
    rec = dict(rec, submitted_at=time.strftime("%Y-%m-%d %H:%M:%S"))
    rec["record_sha256"] = S.canonical(rec)
    rec["prev_sha256"] = old[-1]["record_sha256"] if old else None
    os.makedirs(os.path.dirname(_store(base)), exist_ok=True)
    with open(_store(base), "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec, flags


def verify_chain(base):
    prev, errs = None, []
    for i, r in enumerate(load(base)):
        if r.get("prev_sha256") != prev:
            errs.append(f"line {i + 1}: chain broken")
        if S.canonical(r) != r.get("record_sha256"):
            errs.append(f"line {i + 1}: content changed after locking")
        prev = r.get("record_sha256")
    return errs


def legacy_finals(base):
    """{study: [(reader_code, path)]} for historical review/<study>_final_<name>.json. Reader names are replaced by
    pseudonymous codes R1, R2 ... (sorted names) and never printed."""
    rv = os.path.join(base, "review")
    if not os.path.isdir(rv):
        return {}
    found = []
    for f in os.listdir(rv):
        if "_final_" in f and f.endswith(".json") and f.startswith("Study-"):
            st, name = f[:-5].split("_final_", 1)
            found.append((st, name, os.path.join(rv, f)))
    code = {n: f"R{i + 1}" for i, n in enumerate(sorted({n for _, n, _ in found}))}
    out = {}
    for st, n, p in found:
        out.setdefault(st, []).append((code[n], p))
    return out


def status(base):
    recs = load(base)
    leg = legacy_finals(base)
    out = {}
    for st in sorted({r["study"] for r in recs} | set(leg)):
        rs = [r for r in recs if r["study"] == st]
        for code, p in leg.get(st, []):
            with open(p) as f:
                rs.append(S.legacy_from_final(st, code, json.load(f)))
        out[st] = {h: v["level"] for h, v in S.reference_label(rs).items()}
    return out


def _outside(base, out):
    b, o = os.path.realpath(base), os.path.realpath(out)
    return not (o == b or o.startswith(b + os.sep))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["worklist", "validate", "submit", "status"])
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--manifest", default="")
    ap.add_argument("--grades", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--record", default="")
    ap.add_argument("--supersede", default=None)
    ap.add_argument("--reason", default="")
    ap.add_argument("--plan", default=None, help="Mac-local phaseA_plan.csv: A1 exams then refuse a Phase A by R1 (R2 required)")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base))
    if a.cmd == "worklist":
        if not a.out or not _outside(B, a.out):
            sys.exit("--out is required and must be outside the project")
        with open(a.manifest) as f:
            man = json.load(f)
        gp = a.grades or os.path.join(B, "review", "radiologist_grades.csv")
        grades = {}
        if os.path.exists(gp):
            with open(gp, newline="") as f:
                grades = {r.get("study_id"): r for r in csv.DictReader(f)}
        rows = plan(man, grades)
        os.makedirs(a.out, exist_ok=True)
        keys = ["study", "tier", "reasons", "mri_access", "partition", "independent_free_read"]
        with open(os.path.join(a.out, "phaseA_plan.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
        with open(os.path.join(a.out, "phaseA_reader_list.txt"), "w") as f:
            f.write("\n".join(reader_list(rows)) + "\n")
        sm = summary(rows)
        with open(os.path.join(a.out, "phaseA_plan_summary.json"), "w") as f:
            json.dump(sm, f, indent=1)
        print(json.dumps(sm, indent=1))
        return 0
    if a.cmd == "validate":
        with open(a.record) as f:
            rec = json.load(f)
        try:
            print(json.dumps(dict(ok=True, flags=S.validate(rec))))
            return 0
        except S.RecordError as e:
            print(json.dumps(dict(ok=False, error=str(e)))); return 3
    if a.cmd == "submit":
        with open(a.record) as f:
            rec = json.load(f)
        try:
            r, fl = submit(B, rec, a.supersede, a.reason, plan_path=a.plan)
            print(json.dumps(dict(ok=True, record_sha256=r["record_sha256"], flags=fl))); return 0
        except S.RecordError as e:
            print(json.dumps(dict(ok=False, error=str(e)))); return 3
    st = status(B)
    lv = {}
    for v in st.values():
        for h in S.HEMIS:
            lv[v[h]] = lv.get(v[h], 0) + 1
    print(json.dumps(dict(n_studies=len(st), hemispheres_by_level=lv, chain_errors=verify_chain(B)), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
