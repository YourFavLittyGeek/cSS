"""Isolated tests for Phase 2 Server Mode: auth, rate limit, admin, audit log, claim locks, and route gating."""
import os
import sys
import tempfile
import threading
import time
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_APP_DIR = os.path.join(_ROOT, "app")
_SCR_DIR = os.path.join(_ROOT, "scripts")
for _d in (_APP_DIR, _SCR_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import audit_log as AL
import review_io as RIO
import safe_json as SJ
import server_api as SAPI
import server_auth as SA


class TestPhase2AuthAndAdmin(unittest.TestCase):
    def test_fake_directory_backend_and_allow_list(self):
        with tempfile.TemporaryDirectory() as ad:
            backend = SA.FakeDirectoryBackend({"user001": "dir-pass-1", "user002": "dir-pass-2"})
            mgr = SA.AuthManager(ad, backend=backend)
            mgr.bootstrap_admin("user001")
            r_no = mgr.login("user002", "dir-pass-2")
            self.assertFalse(r_no["ok"])
            r_adm = mgr.login("user001", "dir-pass-1")
            self.assertTrue(r_adm["ok"])
            tok_adm = r_adm["token"]
            self.assertTrue(mgr.add_user(tok_adm, "user002", SA.ROLE_BLIND)["ok"])
            r_u2 = mgr.login("user002", "dir-pass-2")
            self.assertTrue(r_u2["ok"])
            self.assertTrue(r_u2["capabilities"]["blind_forced"])
            self.assertFalse(r_u2["capabilities"]["can_see_identity"])

    def test_generic_error_and_rate_limiter_protects_directory(self):
        with tempfile.TemporaryDirectory() as ad:
            calls = []

            class CountingDirBackend(SA.FakeDirectoryBackend):
                def authenticate(self, lanid, password, user_rec):
                    calls.append(lanid)
                    return super().authenticate(lanid, password, user_rec)

            limiter = SA.LoginRateLimiter(max_attempts=3, window_s=60, block_s=60)
            mgr = SA.AuthManager(ad, backend=CountingDirBackend({"user001": "dir-pass-1"}), rate_limiter=limiter)
            mgr.bootstrap_admin("user001")
            r_unknown = mgr.login("nouser99", "wrong", client_ip="10.0.0.1")
            r_wrong = mgr.login("user001", "wrong", client_ip="10.0.0.2")
            self.assertEqual(r_unknown["error"], r_wrong["error"])
            self.assertEqual(r_unknown["error"], "invalid credentials")
            mgr.login("user001", "wrong", client_ip="10.0.0.2")
            mgr.login("user001", "wrong", client_ip="10.0.0.2")
            # 4th attempt is blocked by Percival BEFORE touching the directory backend
            before = len(calls)
            r_blk = mgr.login("user001", "dir-pass-1", client_ip="10.0.0.3")
            self.assertFalse(r_blk["ok"])
            self.assertIn("too many", r_blk["error"])
            self.assertEqual(len(calls), before)

    def test_local_backend_lockout_first_login_and_last_admin_rule(self):
        with tempfile.TemporaryDirectory() as ad:
            backend = SA.LocalAuthBackend(max_failures=3, lockout_s=60)
            limiter = SA.LoginRateLimiter(max_attempts=20, window_s=60, block_s=60)
            mgr = SA.AuthManager(ad, backend=backend, session_timeout_s=10, rate_limiter=limiter)
            mgr.bootstrap_admin("user001", password="InitialPassword1!")
            r1 = mgr.login("user001", "InitialPassword1!")
            self.assertTrue(r1["ok"])
            self.assertTrue(r1["must_change_password"])
            tok = r1["token"]
            self.assertTrue(mgr.change_password(tok, "InitialPassword1!", "NewStrongPass2!")["ok"])
            self.assertFalse(mgr.remove_user(tok, "user001")["ok"])
            self.assertFalse(mgr.change_role(tok, "user001", SA.ROLE_EXPERT)["ok"])
            self.assertTrue(mgr.add_user(tok, "user002", SA.ROLE_REVIEWER, temp_password="TempUser002!")["ok"])
            r2 = mgr.login("user002", "TempUser002!")
            self.assertFalse(mgr.change_role(r2["token"], "user002", SA.ROLE_ADMIN)["ok"])
            self.assertTrue(mgr.remove_user(tok, "user002")["ok"])
            self.assertIsNone(mgr.validate_session(r2["token"]))
            self.assertFalse(mgr.login("user001", "wrong1")["ok"])
            self.assertFalse(mgr.login("user001", "wrong2")["ok"])
            self.assertFalse(mgr.login("user001", "wrong3")["ok"])
            locked = mgr.login("user001", "NewStrongPass2!")
            self.assertFalse(locked["ok"])
            self.assertIn("locked", locked["error"])

    def test_session_expiry(self):
        with tempfile.TemporaryDirectory() as ad:
            mgr = SA.AuthManager(ad, backend=SA.FakeDirectoryBackend({"user001": "p1"}), session_timeout_s=0.05)
            mgr.bootstrap_admin("user001")
            tok = mgr.login("user001", "p1")["token"]
            self.assertIsNotNone(mgr.validate_session(tok))
            time.sleep(0.08)
            self.assertIsNone(mgr.validate_session(tok))

    def test_concurrent_last_admin_removal(self):
        with tempfile.TemporaryDirectory() as ad:
            mgr = SA.AuthManager(ad, backend=SA.FakeDirectoryBackend({"user001": "p1", "user002": "p2"}))
            mgr.bootstrap_admin("user001")
            t1 = mgr.login("user001", "p1")["token"]
            mgr.add_user(t1, "user002", SA.ROLE_ADMIN)
            t2 = mgr.login("user002", "p2")["token"]
            results = []
            barrier = threading.Barrier(2)

            def drop(tok, target):
                barrier.wait()
                results.append(mgr.remove_user(tok, target)["ok"])

            th1 = threading.Thread(target=drop, args=(t1, "user002"))
            th2 = threading.Thread(target=drop, args=(t2, "user001"))
            th1.start(); th2.start(); th1.join(); th2.join()
            self.assertEqual(sum(1 for x in results if x), 1)


class TestPhase2AuditClaimsAndGating(unittest.TestCase):
    def test_audit_sanitizes_identifiers_and_passwords(self):
        with tempfile.TemporaryDirectory() as ad:
            log = AL.AuditLog(ad)
            log.record("user001", "identity_revealed", target="SYN001", detail={"mrn": "12345", "password": "secret", "reason": "qc"})
            entries = log.read_recent()
            self.assertEqual(len(entries), 1)
            self.assertNotIn("mrn", entries[0]["detail"])
            self.assertNotIn("password", entries[0]["detail"])
            self.assertEqual(entries[0]["detail"]["reason"], "qc")

    def test_concurrent_claims_and_enforcement(self):
        with tempfile.TemporaryDirectory() as ad:
            api = SAPI.ServerAPI(ad, auth=SA.AuthManager(ad, backend=SA.FakeDirectoryBackend({f"user00{i}": "p" for i in range(1, 6)})))
            api.auth.bootstrap_admin("user001")
            t1 = api.handle_post("/api/auth/login", {"lanid": "user001", "password": "p"})["token"]
            tokens = [t1]
            for i in range(2, 6):
                api.handle_post("/api/admin/users", {"lanid": f"user00{i}", "role": SA.ROLE_REVIEWER}, token=t1)
                tokens.append(api.handle_post("/api/auth/login", {"lanid": f"user00{i}", "password": "p"})["token"])
            winners = []
            barrier = threading.Barrier(len(tokens))

            def try_claim(tok):
                barrier.wait()
                r = api.handle_post("/api/study/claim", {"code": "SYN001"}, token=tok)
                if r.get("ok"):
                    winners.append(r["claimed_by"])

            ths = [threading.Thread(target=try_claim, args=(t,)) for t in tokens]
            [t.start() for t in ths]; [t.join() for t in ths]
            self.assertEqual(len(winners), 1)
            other_tok = next(t for i, t in enumerate(tokens, 1) if f"user00{i}" != winners[0])
            err = api.require_claim("SYN001", other_tok, server_mode=True)
            self.assertIsNotNone(err)
            self.assertIn(f"claimed by {winners[0]}", err["error"])

    def test_route_gating_and_per_user_state(self):
        with tempfile.TemporaryDirectory() as ad:
            api = SAPI.ServerAPI(ad, auth=SA.AuthManager(ad, backend=SA.FakeDirectoryBackend({"user001": "p1", "user002": "p2", "user003": "p3"})))
            api.auth.bootstrap_admin("user001")
            t_adm = api.handle_post("/api/auth/login", {"lanid": "user001", "password": "p1"})["token"]
            api.handle_post("/api/admin/users", {"lanid": "user002", "role": SA.ROLE_REVIEWER}, token=t_adm)
            api.handle_post("/api/admin/users", {"lanid": "user003", "role": SA.ROLE_BLIND}, token=t_adm)
            t_rev = api.handle_post("/api/auth/login", {"lanid": "user002", "password": "p2"})["token"]
            t_bld = api.handle_post("/api/auth/login", {"lanid": "user003", "password": "p3"})["token"]

            # Mac mode (server_mode=False): no session required
            self.assertEqual(api.authorize_request("/", token="", server_mode=False)[0], 200)
            # Server mode: public routes allowed, everything else 401 without session
            self.assertEqual(api.authorize_request("/login", token="", server_mode=True)[0], 200)
            self.assertEqual(api.authorize_request("/api/auth/login", token="", server_mode=True)[0], 200)
            for p in ("/", "/admin", "/api/state", "/api/study/claims", "/api/admin/users", "/api/train/status"):
                self.assertEqual(api.authorize_request(p, token="", server_mode=True)[0], 401, p)
            # Role checks
            self.assertEqual(api.authorize_request("/api/admin/users", token=t_rev, server_mode=True)[0], 403)
            self.assertEqual(api.authorize_request("/api/train/start", token=t_rev, server_mode=True)[0], 403)
            self.assertEqual(api.authorize_request("/api/id/reveal", token=t_rev, server_mode=True)[0], 403)
            self.assertEqual(api.authorize_request("/api/viewer_ident", token=t_bld, server_mode=True)[0], 403)
            self.assertEqual(api.authorize_request("/api/export", token=t_bld, server_mode=True)[0], 403)
            self.assertEqual(api.authorize_request("/api/admin/users", token=t_adm, server_mode=True)[0], 200)
            # Per-LANID state isolation
            api.auth.set_user_state(t_adm, "viewer_settings", {"theme": "dark"})
            api.auth.set_user_state(t_rev, "viewer_settings", {"theme": "light"})
            self.assertEqual(api.auth.get_user_state(t_adm, "viewer_settings")["theme"], "dark")
            self.assertEqual(api.auth.get_user_state(t_rev, "viewer_settings")["theme"], "light")

    def test_named_lock_contention(self):
        with tempfile.TemporaryDirectory() as td:
            lock_path = os.path.join(td, "SYN001.lock")
            counter_path = os.path.join(td, "count.txt")
            with open(counter_path, "w", encoding="utf-8") as f:
                f.write("0")
            errs = []

            def worker():
                try:
                    for _ in range(10):
                        with RIO.named_lock(lock_path, timeout=5.0):
                            with open(counter_path, "r", encoding="utf-8") as f:
                                v = int(f.read().strip())
                            with open(counter_path, "w", encoding="utf-8") as f:
                                f.write(str(v + 1))
                except Exception as e:
                    errs.append(e)

            ths = [threading.Thread(target=worker) for _ in range(4)]
            [t.start() for t in ths]; [t.join() for t in ths]
            self.assertEqual(errs, [])
            self.assertEqual(int(open(counter_path, encoding="utf-8").read().strip()), 40)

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
