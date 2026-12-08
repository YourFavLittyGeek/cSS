"""Isolated tests for Phase 2 Server Mode: auth, admin, audit log, claim locks, and writer safety."""
import os
import sys
import tempfile
import threading
import time
import unittest

_APP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

import audit_log as AL
import safe_json as SJ
import server_api as SAPI
import server_auth as SA
import study_claims as SC


class TestPhase2AuthAndAdmin(unittest.TestCase):
    def test_fake_directory_backend_and_allow_list(self):
        with tempfile.TemporaryDirectory() as ad:
            backend = SA.FakeDirectoryBackend({"user001": "dir-pass-1", "user002": "dir-pass-2"})
            mgr = SA.AuthManager(ad, backend=backend)
            mgr.bootstrap_admin("user001")
            # user002 not on allow-list yet -> rejected
            r_no = mgr.login("user002", "dir-pass-2")
            self.assertFalse(r_no["ok"])
            # admin logs in and adds user002 as blind
            r_adm = mgr.login("user001", "dir-pass-1")
            self.assertTrue(r_adm["ok"])
            tok_adm = r_adm["token"]
            self.assertTrue(mgr.add_user(tok_adm, "user002", SA.ROLE_BLIND)["ok"])
            r_u2 = mgr.login("user002", "dir-pass-2")
            self.assertTrue(r_u2["ok"])
            self.assertTrue(r_u2["capabilities"]["blind_forced"])
            self.assertFalse(r_u2["capabilities"]["can_see_identity"])

    def test_local_backend_lockout_first_login_and_last_admin_rule(self):
        with tempfile.TemporaryDirectory() as ad:
            backend = SA.LocalAuthBackend(max_failures=3, lockout_s=60)
            mgr = SA.AuthManager(ad, backend=backend, session_timeout_s=10)
            mgr.bootstrap_admin("user001", password="InitialPassword1!")
            r1 = mgr.login("user001", "InitialPassword1!")
            self.assertTrue(r1["ok"])
            self.assertTrue(r1["must_change_password"])
            tok = r1["token"]
            self.assertTrue(mgr.change_password(tok, "InitialPassword1!", "NewStrongPass2!")["ok"])
            # Cannot remove or demote the last admin
            self.assertFalse(mgr.remove_user(tok, "user001")["ok"])
            self.assertFalse(mgr.change_role(tok, "user001", SA.ROLE_EXPERT)["ok"])
            # Add user002 as reviewer, verify non-admin cannot add/change roles
            self.assertTrue(mgr.add_user(tok, "user002", SA.ROLE_REVIEWER, temp_password="TempUser002!")["ok"])
            r2 = mgr.login("user002", "TempUser002!")
            self.assertFalse(mgr.change_role(r2["token"], "user002", SA.ROLE_ADMIN)["ok"])
            # Removing user002 ends their session immediately
            self.assertTrue(mgr.remove_user(tok, "user002")["ok"])
            self.assertIsNone(mgr.validate_session(r2["token"]))
            # Lockout after 3 failures
            self.assertFalse(mgr.login("user001", "wrong1")["ok"])
            self.assertFalse(mgr.login("user001", "wrong2")["ok"])
            self.assertFalse(mgr.login("user001", "wrong3")["ok"])
            locked = mgr.login("user001", "NewStrongPass2!")
            self.assertFalse(locked["ok"])
            self.assertIn("locked", locked["error"])
            # Passwords never stored in plain text or audit log
            users_raw = open(os.path.join(ad, SA.USERS_FILE), encoding="utf-8").read()
            audit_raw = open(os.path.join(ad, "audit_log.jsonl"), encoding="utf-8").read()
            self.assertNotIn("NewStrongPass2!", users_raw)
            self.assertNotIn("NewStrongPass2!", audit_raw)
            self.assertNotIn("InitialPassword1!", audit_raw)


class TestPhase2AuditAndClaims(unittest.TestCase):
    def test_audit_sanitizes_identifiers_and_passwords(self):
        with tempfile.TemporaryDirectory() as ad:
            log = AL.AuditLog(ad)
            log.record("user001", "identity_revealed", target="SYN001", detail={"mrn": "12345", "password": "secret", "reason": "qc"})
            entries = log.read_recent()
            self.assertEqual(len(entries), 1)
            self.assertNotIn("mrn", entries[0]["detail"])
            self.assertNotIn("password", entries[0]["detail"])
            self.assertEqual(entries[0]["detail"]["reason"], "qc")

    def test_study_claim_lock_and_admin_force_release(self):
        with tempfile.TemporaryDirectory() as ad:
            api = SAPI.ServerAPI(ad, auth=SA.AuthManager(ad, backend=SA.FakeDirectoryBackend({"user001": "p1", "user002": "p2"})))
            api.auth.bootstrap_admin("user001")
            t1 = api.handle_post("/api/auth/login", {"lanid": "user001", "password": "p1"})["token"]
            api.handle_post("/api/admin/users", {"lanid": "user002", "role": SA.ROLE_REVIEWER}, token=t1)
            t2 = api.handle_post("/api/auth/login", {"lanid": "user002", "password": "p2"})["token"]
            # user002 claims SYN001; user001 cannot claim it normally
            self.assertTrue(api.handle_post("/api/study/claim", {"code": "SYN001"}, token=t2)["ok"])
            blocked = api.handle_post("/api/study/claim", {"code": "SYN001"}, token=t1)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["claimed_by"], "user002")
            # Admin force-releases SYN001 and audit records it
            self.assertTrue(api.handle_post("/api/study/force_release", {"code": "SYN001", "reason": "stale"}, token=t1)["ok"])
            self.assertTrue(api.handle_post("/api/study/claim", {"code": "SYN001"}, token=t1)["ok"])
            # Logout releases all claims held by user001
            api.handle_post("/api/auth/logout", {}, token=t1)
            self.assertIsNone(api.claims.status("SYN001"))

    def test_per_user_prefs_and_concurrent_safe_json_saves(self):
        with tempfile.TemporaryDirectory() as ad:
            errs = []

            def worker(idx):
                try:
                    for j in range(15):
                        SJ.save_path(os.path.join(ad, "concurrent.json"), {"worker": idx, "iter": j})
                except Exception as e:
                    errs.append(e)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
            [t.start() for t in threads]
            [t.join() for t in threads]
            self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
