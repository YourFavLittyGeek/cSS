"""Server-mode HTTP API handlers, route gating, role checks, and claim enforcement."""
import os

from audit_log import AuditLog
from server_auth import AuthManager, ROLE_ADMIN, ROLE_BLIND, ROLE_EXPERT, role_capabilities
from study_claims import StudyClaimManager

PUBLIC_ROUTES = frozenset({"/login", "/api/auth/login", "/api/auth/me", "/favicon.ico"})


def is_server_mode(settings: dict | None = None) -> bool:
    """Explicit server-mode switch (off on the Mac desktop app by default)."""
    env = os.environ.get("PERCIVAL_SERVER_MODE", "").strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    if env in ("0", "false", "no", "off"):
        return False
    return bool((settings or {}).get("server_mode", False))


class ServerAPI:
    """Stateless-per-request facade over AuthManager, StudyClaimManager, and AuditLog."""

    def __init__(self, app_data_dir: str, auth: AuthManager | None = None):
        self.audit = AuditLog(app_data_dir)
        self.auth = auth or AuthManager(app_data_dir, audit=self.audit)
        self.claims = StudyClaimManager(app_data_dir, audit=self.audit)

    def authorize_request(self, path: str, token: str = "", server_mode: bool = False):
        """Enforce session + per-route role checks when server_mode is True.

        Returns (status_code, session_or_none, error_dict_or_none).
        """
        if not server_mode:
            return 200, self.auth.validate_session(token), None
        sess = self.auth.validate_session(token)
        if path in PUBLIC_ROUTES:
            return 200, sess, None
        if not sess:
            return 401, None, {"ok": False, "error": "authentication required"}
        if sess.must_change_password and path not in ("/api/auth/change_password", "/api/auth/logout"):
            return 403, sess, {"ok": False, "error": "password change required", "must_change_password": True}
        role = sess.role
        if (
            path == "/admin"
            or path.startswith("/api/admin/")
            or path.startswith("/api/train/")
            or path.startswith("/api/percival/train")
            or path == "/api/study/force_release"
        ):
            if role != ROLE_ADMIN:
                return 403, sess, {"ok": False, "error": "admin role required"}
        if path.startswith("/api/id/reveal") or path.startswith("/api/id/audit"):
            if role not in (ROLE_ADMIN, ROLE_EXPERT):
                return 403, sess, {"ok": False, "error": "expert or admin role required"}
        if (
            path.startswith("/api/id/")
            or path == "/api/viewer_ident"
            or path in ("/api/share", "/api/export")
        ):
            if role == ROLE_BLIND:
                return 403, sess, {"ok": False, "error": "blind role sees study codes only"}
        return 200, sess, None

    def require_claim(self, study_code: str, token: str = "", server_mode: bool = True) -> dict | None:
        """Refuse study mutations unless the caller holds the claim lock in server mode."""
        if not server_mode or not study_code:
            return None
        sess = self.auth.validate_session(token)
        if not sess:
            return {"ok": False, "error": "authentication required"}
        cur = self.claims.status(study_code)
        if not cur:
            return {"ok": False, "error": "study must be claimed before saving"}
        if cur.get("claimed_by") != sess.lanid:
            return {"ok": False, "error": f"claimed by {cur.get('claimed_by')}", "claimed_by": cur.get("claimed_by")}
        return None

    def handle_get(self, path: str, token: str = "", query: dict | None = None, server_mode: bool = False) -> dict | None:
        if path == "/api/auth/me":
            sess = self.auth.validate_session(token)
            if not sess:
                return {"ok": False, "authenticated": False, "server_mode": server_mode}
            return {
                "ok": True,
                "authenticated": True,
                "server_mode": server_mode,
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
            if not sess or sess.role != ROLE_ADMIN:
                return {"ok": False, "error": "admin role required"}
            limit = int((query or {}).get("limit", [200])[0]) if isinstance((query or {}).get("limit"), list) else 200
            return {"ok": True, "entries": self.audit.read_recent(limit=limit)}
        if path == "/api/study/claims":
            if server_mode and not self.auth.validate_session(token):
                return {"ok": False, "error": "authentication required"}
            return {"ok": True, "claims": self.claims.all_claims()}
        return None

    def handle_post(self, path: str, data: dict, token: str = "", client_ip: str = "") -> dict | None:
        if path == "/api/auth/login":
            return self.auth.login(data.get("lanid", ""), data.get("password", ""), client_ip=client_ip)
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
