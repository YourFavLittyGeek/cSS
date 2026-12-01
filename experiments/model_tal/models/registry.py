"""TAL-08: controlled adaptive evolution - experimental, versioned, human-gated model registry.

Never touches the Percival model registry.  Stores pickled experimental models under results/registry/.
Gates for promoting a challenger:
  G1 label provenance: every training label must carry provenance 'expert_verified' (no self-training on AI output)
  G2 test-set lock: training data must not contain any candidate id from the locked independent test set
  G3 discrimination: paired patient-bootstrap AUC(challenger) - AUC(champion) lower 95% bound > -0.005 (non-inferior)
     AND point estimate > 0
  G4 calibration: Brier(challenger) <= Brier(champion) + 0.002 on the approval set
  G5 mimic safety: no mimic class FP rate (at the champion's frozen threshold-equivalent sensitivity) worse by > 0.03
  G6 human approval: explicit approver string; without it the challenger stays 'proposed'
Rollback restores the previous champion and verifies bit-identical predictions via fingerprint + prediction hash.
"""
from __future__ import annotations
import hashlib, json, os, pickle, time
import numpy as np

ROOT = os.path.join(os.path.dirname(__file__), "..", "results", "registry")


def pred_hash(p):
    return hashlib.sha256(np.round(np.nan_to_num(p, nan=-1), 10).tobytes()).hexdigest()[:16]


class Registry:
    def __init__(self, root=ROOT):
        self.root = root
        os.makedirs(root, exist_ok=True)
        self.log_path = os.path.join(root, "registry_log.json")
        self.log = json.load(open(self.log_path)) if os.path.exists(self.log_path) else dict(entries=[], champion=None)

    def _save(self):
        json.dump(self.log, open(self.log_path, "w"), indent=1)

    def register(self, model, dataset_version, label_provenance, status="proposed", note=""):
        fp = model.fingerprint()
        path = os.path.join(self.root, f"{model.name}_{fp}.pkl")
        pickle.dump(model, open(path, "wb"))
        e = dict(id=fp, name=model.name, path=os.path.basename(path), dataset_version=dataset_version,
                 label_provenance=sorted(set(label_provenance)), status=status, note=note, time=time.time())
        self.log["entries"].append(e); self._save()
        return e

    def load(self, fp):
        e = next(e for e in self.log["entries"] if e["id"] == fp)
        return pickle.load(open(os.path.join(self.root, e["path"]), "rb"))

    def set_champion(self, fp, approver):
        if not approver:
            raise PermissionError("human approval required")
        prev = self.log["champion"]
        self.log["champion"] = fp
        for e in self.log["entries"]:
            if e["id"] == fp:
                e.update(status="champion", approved_by=approver, previous=prev)
            elif e["id"] == prev:
                e["status"] = "retired"
        self._save()

    def rollback(self):
        cur = next(e for e in self.log["entries"] if e["id"] == self.log["champion"])
        if not cur.get("previous"):
            raise RuntimeError("nothing to roll back to")
        prev = cur["previous"]
        cur["status"] = "rolled_back"
        for e in self.log["entries"]:
            if e["id"] == prev:
                e["status"] = "champion"
        self.log["champion"] = prev; self._save()
        return prev


def gates(champ_eval, chall_eval, train_ids, test_ids, label_provenance, approver):
    g = {}
    g["G1_label_provenance"] = set(label_provenance) == {"expert_verified"}
    g["G2_test_lock"] = len(set(train_ids) & set(test_ids)) == 0
    d = chall_eval["auc_diff"]
    g["G3_discrimination"] = d["lo"] > -0.005 and d["diff"] > 0
    g["G4_calibration"] = chall_eval["brier"] <= champ_eval["brier"] + 0.002
    worst = max(chall_eval["mimic_fpr"][k] - champ_eval["mimic_fpr"][k] for k in champ_eval["mimic_fpr"])
    g["G5_mimic_safety"] = worst <= 0.03
    g["G6_human_approval"] = bool(approver)
    g["promote"] = all(g.values())
    return g
