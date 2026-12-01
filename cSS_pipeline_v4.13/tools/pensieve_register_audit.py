#!/usr/bin/env python3
"""Preserve an audit in Pensieve as an immutable experiment record (2026-12-01).

usage: pensieve_register_audit.py PROJECT RESULTS_DIR --id NAME --title TITLE --commit SHA [--findings findings.json] [--accepted "note"]
Writes PROJECT/percival/experiments/audit_<NAME>.json once (refused if it exists: earlier results are never overwritten). The record holds the
audit's full results (audit_results.json), the sha256 of every result file and of the report, the tool, the commit, and the findings with
their status. It then re-indexes the Pensieve experiments table (derived, rebuilt from the records). Nothing else in the project is touched."""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def register(project, results, rid, title, commit, findings, accepted=""):
    from uengine import pensieve_index as PI
    d = os.path.join(project, "percival", "experiments"); os.makedirs(d, exist_ok=True); p = os.path.join(d, f"audit_{rid}.json")
    if os.path.exists(p): raise SystemExit(f"{p} exists - audit records are immutable (choose a new --id)")
    files = {f: sha(os.path.join(results, f)) for f in sorted(os.listdir(results)) if os.path.isfile(os.path.join(results, f))}
    res = json.load(open(os.path.join(results, "audit_results.json"))) if "audit_results.json" in files else None
    rec = dict(schema="percival-audit-record/1.0", id=f"audit_{rid}", kind="audit", title=title, created=time.strftime("%Y-%m-%d %H:%M:%S"), commit=commit,
               accepted=accepted, synthetic=False, results_dir=os.path.basename(os.path.abspath(results)), files_sha256=files,
               data_hash=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16], findings=findings, results=res,
               note="preserved as recorded; later audits are new records and never replace this one")
    with open(p + ".tmp", "w") as f: json.dump(rec, f, indent=1)
    try: os.link(p + ".tmp", p)
    finally: os.remove(p + ".tmp")
    return p, PI.update_experiments(project)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    opt = lambda k, d="": a[a.index(k) + 1] if k in a else d
    fnd = json.load(open(opt("--findings"))) if opt("--findings") else []
    p, ix = register(a[0], a[1], opt("--id", "audit"), opt("--title", "audit"), opt("--commit"), fnd, opt("--accepted"))
    print(f"recorded {p}; Pensieve experiments index: {ix}")
