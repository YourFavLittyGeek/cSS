"""Server-mode HTTP API handlers for Auth, Admin, Audit Log, and Study Claim Locks."""
from audit_log import AuditLog
from server_auth import AuthManager, role_capabilities
from study_claims import StudyClaimManager


class ServerAPI:
    """Stateless-per-request facade over AuthManager, StudyClaimManager, and AuditLog."""

    def __init__(self, app_data_dir: str, auth: AuthManager | None = None):
        self.audit = AuditLog(app_data_dir)
        self.auth = auth or AuthManager(app_data_dir, audit=self.audit)
        self.claims = StudyClaimManager(app_data_dir, audit=self.audit)

    def handle_get(self, path: str, token: str = "", query: dict | None = None) -> dict | None:
        if path == "/api/auth/me":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "authenticated": False}
            return {
                "ok": True,
                "authenticated": True,
                "lanid": sess.lanid,
                "role": sess.role,
                "capabilities": role_capabilities(sess.role),
                "must_change_password": sess.must_change_password,
                "prefs": dict(sess.prefs),
            }
        if path == "/api/admin/users":
            return self.auth.list_users(token)
        if path == "/api/admin/audit":
            sess = self.auth.validate_session(token)
            if not sess or sess.role != "admin":
                return {"ok": False, "error": "admin role required"}
            limit = int((query or {}).get("limit", [200])[0]) if isinstance((query or {}).get("limit"), list) else 200
            return {"ok": True, "entries": self.audit.read_recent(limit=limit)}
        if path == "/api/study/claims":
            return {"ok": True, "claims": self.claims.all_claims()}
        return None

    def handle_post(self, path: str, data: dict, token: str = "") -> dict | None:
        if path == "/api/auth/login":
            return self.auth.login(data.get("lanid", ""), data.get("password", ""))
        if path == "/api/auth/logout":
            sess = self.auth.validate_session(token)
            ok = self.auth.logout(token)
            if sess:
                self.claims.release_all_for_user(sess.lanid)
            return {"ok": ok}
        if path == "/api/auth/change_password":
            return self.auth.change_password(token, data.get("old_password", ""), data.get("new_password", ""))
        if path == "/api/auth/prefs":
            return self.auth.set_user_pref(token, data.get("key", ""), data.get("value"))
        if path == "/api/admin/users":
            return self.auth.add_user(token, data.get("lanid", ""), data.get("role", ""), data.get("temp_password"))
        if path == "/api/admin/role":
            return self.auth.change_role(token, data.get("lanid", ""), data.get("role", ""))
        if path == "/api/admin/remove_user":
            res = self.auth.remove_user(token, data.get("lanid", ""))
            if res.get("ok"):
                self.claims.release_all_for_user(data.get("lanid", ""))
            return res
        if path == "/api/study/claim":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "error": "authentication required"}
            return self.claims.claim(data.get("code", ""), sess.lanid, ttl_s=data.get("ttl_s"))
        if path == "/api/study/heartbeat":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "error": "authentication required"}
            return self.claims.heartbeat(data.get("code", ""), sess.lanid, ttl_s=data.get("ttl_s"))
        if path == "/api/study/release":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "error": "authentication required"}
            return self.claims.release(data.get("code", ""), sess.lanid)
        if path == "/api/study/force_release":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "error": "authentication required"}
            return self.claims.force_release(data.get("code", ""), sess.lanid, sess.role, reason=data.get("reason", ""))
        return None
