"""rank_candidates.py on a synthetic label table with a hand-written model (no images). It replaces the rank part of
check_ranker.py, which needed the retired trainer (train_ranker.py) to fit its model.
usage: check_rank_candidates.py    (writes into $CSS_BASE/rank_check/)
score_model / rank_model are appended at the END, every other column unchanged; the model puts the cSS first; a feature
missing from the study is filled with the model's median and named; a study the model was trained on is refused."""
import os, sys, json, subprocess, numpy as np, pandas as pd
B0 = os.environ.get("CSS_BASE", "/tmp"); B = f"{B0}/rank_check"; S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
py = sys.executable
def fail(m): print("FAIL:", m); sys.exit(1)
def run(*a, ok=True):
    r = subprocess.run([py, *a], capture_output=True, text=True, env=dict(os.environ, CSS_BASE=B))
    if ok and r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); fail("step failed: " + " ".join(a))
    return r

os.makedirs(f"{B}/review", exist_ok=True)
for f in os.listdir(f"{B}/review"): os.remove(f"{B}/review/{f}")
rng = np.random.default_rng(1); n = 30; y = (rng.random(n) < 0.3).astype(int); y[0], y[1] = 1, 0
c = pd.DataFrame(dict(cand_id=np.arange(1, n + 1), vox_i=rng.integers(0, 200, n), vox_j=rng.integers(0, 200, n), vox_k=np.arange(n),
                      volume_mm3=np.round(rng.uniform(25, 400, n), 1), darkness_z=np.round(2.5 + 2.0 * y + rng.normal(0, 0.3, n), 3),
                      tube_ratio=np.round(rng.uniform(0, 1, n), 3), score_v4=np.round(rng.uniform(0, 3, n), 3)))
c.to_csv(f"{B}/review/Q06_candidates.csv", index=False)
M = dict(features=["darkness_z", "tube_ratio", "region_z"], impute_median=[3.0, 0.5, -3.0], mean=[3.0, 0.5, -3.0], sd=[1.0, 0.3, 1.0],
         weights=[2.0, 0.1, 0.0], bias=0.0, training_studies=["Q00"], fitted_at="synthetic", n_patients=6, lopo_auc=None,
         baseline="score_v4", baseline_auc=None)
json.dump(M, open(f"{B}/review/ranker_model.json", "w"))
before = pd.read_csv(f"{B}/review/Q06_candidates.csv")
o = run(f"{S}/rank_candidates.py", "Q06").stdout
after = pd.read_csv(f"{B}/review/Q06_candidates.csv")
if list(after.columns) != list(before.columns) + ["score_model", "rank_model"]: fail(f"columns {list(after.columns)}")
if not after[before.columns].equals(before): fail("rank_candidates changed existing columns")
if "region_z" not in o: fail("missing feature not reported")
top = after.sort_values("rank_model").head(int(y.sum())).cand_id.values
if not y[top - 1].all(): fail("model ranking does not put the cSS first")
c.to_csv(f"{B}/review/Q00_candidates.csv", index=False)
if run(f"{S}/rank_candidates.py", "Q00", ok=False).returncode == 0: fail("a training study was ranked without --allow-training-study")
print("rank_candidates: columns appended at the end, others unchanged; cSS ranked first; missing feature filled and named; "
      "training study refused")
print("RESULT rank_candidates OK")
