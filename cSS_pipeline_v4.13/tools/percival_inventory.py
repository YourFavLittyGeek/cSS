#!/usr/bin/env python3
"""Percival inventory (READ ONLY: opens no data file, changes nothing). usage: python tools/percival_inventory.py
Lists the project folders the apps point to, every git checkout of the code, every copy of review data (calls, missed marks,
outlines, detector output) under your home folder and /Volumes, the grade / call-ledger / split files, and which calls files
exist outside the folder that holds the most. Prints file names (study codes) and dates only."""
# Percival inventory: READ ONLY. Lists app project paths, code checkouts and every copy of review data (calls, missed marks, outlines, grades).
import os, glob, time, subprocess, collections
H = os.path.expanduser("~"); T = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
SKIP = {".git", "node_modules", "miniforge3", "miniconda3", "anaconda3", "mambaforge", ".cache", ".conda", "freesurfer", "__pycache__",
        "Library", "Applications", "Music", "Movies", "Pictures", ".npm", ".vscode", "site-packages"}
print("== 1. Project folders the apps point to")
for f in glob.glob(os.path.join(H, "Library/Application Support/*/project_path")) + glob.glob(os.path.join(H, "Library/Application Support/*/*.json")):
    if "ercival" in f or "cSS" in f:
        try: txt = open(f).read().strip()
        except OSError: continue
        if f.endswith("project_path") or "project" in txt[:400].lower(): print(f"  {f.replace(H, '~')}: {txt[:200]}")
roots = [H] + [v for v in glob.glob("/Volumes/*") if not os.path.islink(v)]
proj = collections.defaultdict(lambda: collections.Counter()); newest = collections.defaultdict(float)
calls = collections.defaultdict(dict); grades = []; repos = []
for root in roots:
    base_depth = root.rstrip("/").count("/")
    for d, subs, files in os.walk(root, onerror=lambda e: None):
        depth = d.count("/") - base_depth
        if (".git" in subs or ".git" in files) and "cSS_pipeline_v4.13" in subs: repos.append(d)
        subs[:] = [s for s in subs if s not in SKIP and depth < 8]
        for f in files:
            p = os.path.join(d, f); low = f.lower()
            if os.path.basename(d) == "review":
                P = os.path.dirname(d); k = None
                if "_calls" in f and f.endswith(".csv"): k = "calls"
                elif "_missed_by_" in f and f.endswith(".csv"): k = "missed marks"
                elif "_refmask_by_" in f and f.endswith(".nii.gz"): k = "outlines"
                elif f.endswith("_candidates.nii.gz"): k = "detector output"
                if k:
                    proj[P][k] += 1
                    try: st = os.stat(p)
                    except OSError: continue
                    newest[P] = max(newest[P], st.st_mtime)
                    if k == "calls": calls[P][f] = (st.st_size, st.st_mtime)
            if (("grade" in low or "call_ledger" in low or low in ("study_meta.csv", "grade_split.json")) and low.endswith((".csv", ".xlsx", ".json", ".jsonl"))):
                try: grades.append((p, os.stat(p).st_mtime))
                except OSError: pass
print("\n== 2. Code checkouts (git)")
for r in repos:
    g = lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True).stdout.strip()
    print(f"  {r.replace(H, '~')}: branch {g('rev-parse', '--abbrev-ref', 'HEAD')} at {g('rev-parse', '--short', 'HEAD')} ({g('log', '-1', '--format=%cs')}), "
          f"{len(g('status', '--porcelain').splitlines())} uncommitted changes")
print("\n== 3. Review data per project folder (newest change)")
for P in sorted(proj, key=lambda q: -proj[q]["calls"]):
    c = proj[P]; print(f"  {P.replace(H, '~')}\n     calls {c['calls']}, missed marks {c['missed marks']}, outlines {c['outlines']}, detector output {c['detector output']}, newest {T(newest[P])}")
print("\n== 4. Grade, ledger and split files")
for p, t in sorted(grades, key=lambda x: -x[1])[:40]: print(f"  {T(t)}  {p.replace(H, '~')}")
if len(grades) > 40: print(f"  ... {len(grades) - 40} more")
if calls:
    M = max(calls, key=lambda q: len(calls[q])); print(f"\n== 5. Calls files compared with the largest folder ({M.replace(H, '~')}, {len(calls[M])} files)")
    for P in calls:
        if P == M: continue
        only = [f for f in calls[P] if f not in calls[M]]
        newer = [f for f in calls[P] if f in calls[M] and calls[P][f][1] > calls[M][f][1] + 60 and calls[P][f][0] != calls[M][f][0]]
        if only or newer:
            code = lambda L: ", ".join(sorted({x.split("_calls")[0] for x in L})[:15])
            print(f"  {P.replace(H, '~')}: {len(only)} calls files not in the largest folder ({code(only)}); {len(newer)} newer and different ({code(newer)})")
    print("  (nothing listed = every other copy is the same or older)")
