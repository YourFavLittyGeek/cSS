"""reference_audit/tools/vault_m_overlap.py (P0 follow-up 2, T8b): residue detection and partition overlap on a synthetic
vault (no decryption, no real data); the output must hold counts only."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import importlib.util
import json
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("vault_m_overlap", os.path.join(ROOT, "reference_audit", "tools", "vault_m_overlap.py"))
VM = importlib.util.module_from_spec(spec); spec.loader.exec_module(VM)


def vault(pats, studies=None):
    return dict(patients={u: dict(mrn=m, name="X " + u) for u, m in pats.items()}, studies=studies or {}, history=[])


class TestVaultMOverlap(unittest.TestCase):
    REG = dict(patients={"p1": {}, "p2": {}, "p3": {}}, studies={"s1": dict(patient_uuid="p1")})
    ASSIGN = {"p1": "development", "p2": "test", "p3": "development"}

    def test_no_record(self):
        out = VM.analyse(vault({"p1": "111", "p2": "222", "p3": "333"}), [], self.REG, self.ASSIGN)
        self.assertEqual(out["residue"]["distinct_patient_keys"], 0)
        self.assertTrue(out["verdict"].startswith("NO ORPHANED ENTRY"))
        self.assertEqual(out["overlap_of_residue_patient_keys"]["partition_test"], 0)

    def test_orphan_and_backup_residue(self):
        cur = vault({"p1": "111", "p2": "222", "p3": "333", "old1": "222"})           # orphan with the same key as a test patient
        bak = vault({"p1": "111", "gone": "999", "gone2": " 333 "})                     # removed since the backup
        out = VM.analyse(cur, [bak], self.REG, self.ASSIGN)
        self.assertEqual(out["current_vault"]["patients_not_in_registry"], 1)
        self.assertEqual(out["backups"][0]["patients_absent_from_current"], 2)
        self.assertEqual(out["backups"][0]["of_which_key_absent_from_current"], 1)
        self.assertEqual(out["residue"]["distinct_patient_keys"], 3)                   # 222, 999, 333
        self.assertEqual(out["overlap_of_residue_patient_keys"]["partition_test"], 1)
        self.assertEqual(out["overlap_of_residue_patient_keys"]["partition_development"], 1)
        self.assertTrue(out["verdict"].startswith("ORPHANED ENTRIES FOUND"))

    def test_m_strings_and_counts_only(self):
        cur = vault({"p1": "111", "p2": "222", "p3": "333"})
        cur["history"] = [dict(op="delete", detail="M07 removed")]
        out = VM.analyse(cur, [], self.REG, self.ASSIGN)
        self.assertEqual(out["current_vault"]["strings_naming_M02_M11"], 1)
        txt = json.dumps(out)
        for s in ("111", "222", "333", "X p1", "p1", "M07"):
            self.assertNotIn(s, txt.replace("M02_M11", ""))

    def _project(self, t):
        B = os.path.join(t, "proj")
        for d in ("private/vault_backups", "app_data/identity", "percival/split"):
            os.makedirs(os.path.join(B, d))
        for f in ("private/identity_vault.local.enc", "private/vault_backups/identity_vault.local.1.enc"):
            open(os.path.join(B, f), "w").write("{}")
        json.dump(self.REG, open(os.path.join(B, "app_data/identity/registry.json"), "w"))
        json.dump(dict(assignment=self.ASSIGN), open(os.path.join(B, "percival/split/v002.json"), "w"))
        return B

    def test_integrity_guard(self):
        real = VM.decrypt
        try:
            with tempfile.TemporaryDirectory() as t:
                B = self._project(t); out = os.path.join(t, "out")
                VM.decrypt = lambda p: vault({"p1": "111", "p2": "222", "p3": "333"})
                self.assertEqual(VM.main(["--base", B, "--out", out]), 0)
                o = json.load(open(os.path.join(out, "vault_m_overlap.json")))
                self.assertEqual(len(o["file_integrity"]), 3)
                self.assertTrue(all(x["sha256_before"] == x["sha256_after"] for x in o["file_integrity"]))
                os.remove(os.path.join(out, "vault_m_overlap.json"))
                def tamper(p):                                   # a vault file changes while the tool runs
                    open(os.path.join(B, "private/identity_vault.local.enc"), "a").write(" ")
                    return vault({"p1": "111"})
                VM.decrypt = tamper
                self.assertEqual(VM.main(["--base", B, "--out", out]), 6)
                self.assertFalse(os.path.exists(os.path.join(out, "vault_m_overlap.json")))
        finally:
            VM.decrypt = real

    def test_refuses_out_inside_project(self):
        with self.assertRaises(SystemExit):
            VM.main(["--base", "/tmp/proj", "--out", "/tmp/proj/x"])


if __name__ == "__main__":
    unittest.main()
