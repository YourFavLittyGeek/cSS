"""Authentication interface, pluggable backends, role mapping, sessions, and admin operations.

Mac desktop mode does not require login; Windows/Server mode enables this module.
Passwords are never stored in plain text or logged.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field

import safe_json as SJ
from audit_log import AuditLog

ROLE_ADMIN = "admin"
ROLE_EXPERT = "expert"
ROLE_REVIEWER = "reviewer"
ROLE_BLIND = "blind"
VALID_ROLES = (ROLE_ADMIN, ROLE_EXPERT, ROLE_REVIEWER, ROLE_BLIND)

USERS_FILE = "auth_users.json"


def role_capabilities(role: str) -> dict:
    """Map Percival server roles to identity/blind_gate and app permissions."""
    r = role if role in VALID_ROLES else ROLE_BLIND
    return {
        "role": r,
        "can_admin": r == ROLE_ADMIN,
        "can_train": r == ROLE_ADMIN,
        "can_review": True,
        "can_see_identity": r in (ROLE_ADMIN, ROLE_EXPERT, ROLE_REVIEWER),
        "can_reveal_identity": r in (ROLE_ADMIN, ROLE_EXPERT),
        "blind_forced": r == ROLE_BLIND,
        "is_expert": r in (ROLE_ADMIN, ROLE_EXPERT),
    }


def hash_password(password: str) -> str:
    """Hash a password with scrypt (or argon2/bcrypt if preferred) and a 16-byte salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1$" + base64.b64encode(salt).decode("ascii") + "$" + base64.b64encode(dk).decode("ascii")


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time password verification."""
    if not stored_hash or not password:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
        salt = base64.b64decode(parts[4])
        expected = base64.b64decode(parts[5])
        got = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected))
        return hmac.compare_digest(got, expected)
    except Exception:
        return False


@dataclass
class AuthResult:
    ok: bool
    lanid: str = ""
    role: str = ""
    error: str = ""
    must_change_password: bool = False


class AuthBackend:
    """Abstract authentication backend interface."""

    name = "base"

    def authenticate(self, lanid: str, password: str, user_rec: dict | None) -> AuthResult:
        raise NotImplementedError


class LoginRateLimiter:
    """Per-LANID and per-client-IP login rate limiter, independent of AuthBackend.

    Prevents attackers from locking out real institutional directory accounts via Percival.
    """

    def __init__(self, max_attempts: int = 5, window_s: int = 300, block_s: int = 300):
        self.max_attempts = max_attempts
        self.window_s = window_s
        self.block_s = block_s
        self._lock = threading.RLock()
        self._attempts: dict[str, list[float]] = {}
        self._blocked_until: dict[str, float] = {}

    def _keys(self, lanid: str, client_ip: str) -> list[str]:
        keys = []
        if lanid:
            keys.append(f"user:{lanid}")
        if client_ip:
            keys.append(f"ip:{client_ip}")
        return keys

    def is_blocked(self, lanid: str, client_ip: str = "") -> bool:
        now = time.time()
        with self._lock:
            for k in self._keys(lanid, client_ip):
                if self._blocked_until.get(k, 0.0) > now:
                    return True
        return False

    def record_failure(self, lanid: str, client_ip: str = "") -> None:
        now = time.time()
        cutoff = now - self.window_s
        with self._lock:
            for k in self._keys(lanid, client_ip):
                ts = [t for t in self._attempts.get(k, []) if t >= cutoff]
                ts.append(now)
                self._attempts[k] = ts
                if len(ts) >= self.max_attempts:
                    self._blocked_until[k] = now + self.block_s

    def reset(self, lanid: str, client_ip: str = "") -> None:
        with self._lock:
            for k in self._keys(lanid, client_ip):
                self._attempts.pop(k, None)
                self._blocked_until.pop(k, None)


class FakeDirectoryBackend(AuthBackend):
    """Test-only directory backend (simulates Kerberos / read-only LDAP without network)."""

    name = "directory_fake"

    def __init__(self, directory_passwords: dict[str, str] | None = None):
        self._dir = dict(directory_passwords or {})

    def authenticate(self, lanid: str, password: str, user_rec: dict | None) -> AuthResult:
        if not user_rec or not user_rec.get("active", True):
            return AuthResult(ok=False, error="invalid credentials")
        expected = self._dir.get(lanid)
        if expected is None or not hmac.compare_digest(str(password), str(expected)):
            return AuthResult(ok=False, error="invalid credentials")
        return AuthResult(ok=True, lanid=lanid, role=user_rec["role"])


class LocalAuthBackend(AuthBackend):
    """Fallback Percival-managed accounts keyed by LANID with scrypt hashes and lockout."""

    name = "local"

    def __init__(self, max_failures: int = 5, lockout_s: int = 900):
        self.max_failures = max_failures
        self.lockout_s = lockout_s

    def authenticate(self, lanid: str, password: str, user_rec: dict | None) -> AuthResult:
        if not user_rec or not user_rec.get("active", True):
            return AuthResult(ok=False, error="invalid credentials")
        now = time.time()
        locked_until = float(user_rec.get("locked_until") or 0.0)
        if locked_until > now:
            return AuthResult(ok=False, error="account locked; try again later")
        if not verify_password(password, user_rec.get("password_hash", "")):
            fails = int(user_rec.get("failed_attempts") or 0) + 1
            user_rec["failed_attempts"] = fails
            if fails >= self.max_failures:
                user_rec["locked_until"] = now + self.lockout_s
            return AuthResult(ok=False, error="invalid credentials")
        user_rec["failed_attempts"] = 0
        user_rec["locked_until"] = 0.0
        return AuthResult(
            ok=True,
            lanid=lanid,
            role=user_rec["role"],
            must_change_password=bool(user_rec.get("must_change_password", False)),
        )


@dataclass
class Session:
    token: str
    lanid: str
    role: str
    created_at: float
    last_seen: float
    expires_at: float
    must_change_password: bool = False
    prefs: dict = field(default_factory=dict)


class AuthManager:
    """Manages allow-listed users, pluggable auth backend, sessions, and per-user state."""

    def __init__(
        self,
        app_data_dir: str,
        backend: AuthBackend | None = None,
        session_timeout_s: int = 8 * 3600,
        audit: AuditLog | None = None,
        rate_limiter: LoginRateLimiter | None = None,
    ):
        self.app_data_dir = app_data_dir
        self.backend = backend or LocalAuthBackend()
        self.session_timeout_s = session_timeout_s
        self.audit = audit or AuditLog(app_data_dir)
        self.rate_limiter = rate_limiter or LoginRateLimiter()
        self._lock = threading.RLock()
        self._sessions: dict[str, Session] = {}

    def _load_users(self) -> dict[str, dict]:
        data = SJ.load(self.app_data_dir, USERS_FILE, {"users": {}})
        return dict(data.get("users") or {})

    def _save_users(self, users: dict[str, dict]) -> None:
        SJ.save(self.app_data_dir, USERS_FILE, {"users": users})

    def _active_admin_count(self, users: dict[str, dict]) -> int:
        return sum(1 for u in users.values() if u.get("active", True) and u.get("role") == ROLE_ADMIN)

    def bootstrap_admin(self, lanid: str, password: str | None = None) -> dict:
        """Register an initial admin at install time (only if no admins exist or user missing)."""
        lid = str(lanid or "").strip().lower()
        if not lid:
            raise ValueError("lanid required")
        with self._lock:
            users = self._load_users()
            if lid in users:
                return {"ok": True, "lanid": lid, "existing": True}
            rec = {
                "lanid": lid,
                "role": ROLE_ADMIN,
                "active": True,
                "must_change_password": bool(password),
                "prefs": {},
            }
            if password:
                rec["password_hash"] = hash_password(password)
            users[lid] = rec
            self._save_users(users)
            self.audit.record("system", "user_added", target=lid, detail={"role": ROLE_ADMIN, "bootstrap": True})
            return {"ok": True, "lanid": lid}

    def login(self, lanid: str, password: str, client_ip: str = "") -> dict:
        lid = str(lanid or "").strip().lower()
        with self._lock:
            if self.rate_limiter.is_blocked(lid, client_ip):
                self.audit.record(lid or "unknown", "failed_login", target=lid, detail={"reason": "rate_limited"})
                return {"ok": False, "error": "too many login attempts; try again later"}
            users = self._load_users()
            rec = users.get(lid)
            res = self.backend.authenticate(lid, password, rec)
            if rec is not None and isinstance(self.backend, LocalAuthBackend):
                self._save_users(users)
            if not res.ok:
                self.rate_limiter.record_failure(lid, client_ip)
                self.audit.record(lid or "unknown", "failed_login", target=lid, detail={"reason": "auth_failed"})
                return {"ok": False, "error": res.error}
            self.rate_limiter.reset(lid, client_ip)
            now = time.time()
            tok = secrets.token_urlsafe(32)
            sess = Session(
                token=tok,
                lanid=lid,
                role=res.role,
                created_at=now,
                last_seen=now,
                expires_at=now + self.session_timeout_s,
                must_change_password=res.must_change_password,
                prefs=dict(rec.get("prefs") or {}),
            )
            self._sessions[tok] = sess
            self.audit.record(lid, "login", target=lid, detail={"backend": self.backend.name, "role": res.role})
            return {
                "ok": True,
                "token": tok,
                "lanid": lid,
                "role": res.role,
                "capabilities": role_capabilities(res.role),
                "must_change_password": res.must_change_password,
            }

    def logout(self, token: str) -> bool:
        with self._lock:
            sess = self._sessions.pop(token, None)
            if sess:
                self.audit.record(sess.lanid, "logout", target=sess.lanid)
                return True
            return False

    def validate_session(self, token: str) -> Session | None:
        if not token:
            return None
        now = time.time()
        with self._lock:
            sess = self._sessions.get(token)
            if not sess:
                return None
            if sess.expires_at <= now:
                self._sessions.pop(token, None)
                return None
            sess.last_seen = now
            sess.expires_at = now + self.session_timeout_s
            return sess

    def end_user_sessions(self, lanid: str) -> int:
        lid = str(lanid or "").strip().lower()
        with self._lock:
            dead = [t for t, s in self._sessions.items() if s.lanid == lid]
            for t in dead:
                self._sessions.pop(t, None)
            return len(dead)

    def change_password(self, token: str, old_password: str, new_password: str) -> dict:
        with self._lock:
            sess = self.validate_session(token)
            if not sess:
                return {"ok": False, "error": "invalid session"}
            if len(new_password or "") < 8:
                return {"ok": False, "error": "password must be at least 8 characters"}
            users = self._load_users()
            rec = users.get(sess.lanid)
            if not rec or not verify_password(old_password, rec.get("password_hash", "")):
                return {"ok": False, "error": "current password incorrect"}
            rec["password_hash"] = hash_password(new_password)
            rec["must_change_password"] = False
            self._save_users(users)
            sess.must_change_password = False
            self.audit.record(sess.lanid, "password_changed", target=sess.lanid)
            return {"ok": True}

    def _user_state_path(self, lanid: str) -> str:
        safe_id = re.sub(r"[^a-z0-9._-]", "_", str(lanid or "").lower())
        return os.path.join(self.app_data_dir, "user_state", f"{safe_id}.json")

    def get_user_state(self, token: str, section: str, default=None):
        """Read per-LANID state section (prefs, viewer_settings, review_groups)."""
        with self._lock:
            sess = self.validate_session(token)
            if not sess:
                return default
            p = self._user_state_path(sess.lanid)
            if not os.path.isfile(p):
                return default if default is not None else {}
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data.get(section, default if default is not None else {})
            except Exception:
                return default if default is not None else {}

    def set_user_state(self, token: str, section: str, value) -> dict:
        """Persist per-LANID state section atomically (never global in server mode)."""
        with self._lock:
            sess = self.validate_session(token)
            if not sess:
                return {"ok": False, "error": "invalid session"}
            p = self._user_state_path(sess.lanid)
            cur = {}
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        cur = json.load(f)
                except Exception:
                    cur = {}
            cur[section] = value
            SJ.save_path(p, cur)
            return {"ok": True, "value": value}

    def set_user_pref(self, token: str, key: str, value) -> dict:
        """Per-user state (reviewer preferences, incognito toggle) - never global."""
        with self._lock:
            sess = self.validate_session(token)
            if not sess:
                return {"ok": False, "error": "invalid session"}
            sess.prefs[key] = value
            users = self._load_users()
            if sess.lanid in users:
                prefs = dict(users[sess.lanid].get("prefs") or {})
                prefs[key] = value
                users[sess.lanid]["prefs"] = prefs
                self._save_users(users)
            return {"ok": True, "prefs": dict(sess.prefs)}

    # ------------------------------------------------------------------ Admin operations
    def _require_admin(self, actor_token: str) -> tuple[Session | None, dict | None]:
        sess = self.validate_session(actor_token)
        if not sess:
            return None, {"ok": False, "error": "authentication required"}
        if sess.role != ROLE_ADMIN:
            return None, {"ok": False, "error": "admin role required"}
        return sess, None

    def list_users(self, actor_token: str) -> dict:
        with self._lock:
            _, err = self._require_admin(actor_token)
            if err:
                return err
            users = self._load_users()
            safe_list = [
                {"lanid": u["lanid"], "role": u["role"], "active": u.get("active", True)}
                for u in sorted(users.values(), key=lambda x: x["lanid"])
            ]
            return {"ok": True, "users": safe_list}

    def add_user(self, actor_token: str, lanid: str, role: str, temp_password: str | None = None) -> dict:
        lid = str(lanid or "").strip().lower()
        if not lid:
            return {"ok": False, "error": "lanid required"}
        if role not in VALID_ROLES:
            return {"ok": False, "error": f"invalid role: {role}"}
        with self._lock:
            actor, err = self._require_admin(actor_token)
            if err:
                return err
            users = self._load_users()
            if lid in users and users[lid].get("active", True):
                return {"ok": False, "error": "user already exists"}
            rec = {
                "lanid": lid,
                "role": role,
                "active": True,
                "must_change_password": bool(temp_password),
                "prefs": {},
            }
            if temp_password:
                rec["password_hash"] = hash_password(temp_password)
            users[lid] = rec
            self._save_users(users)
            self.audit.record(actor.lanid, "user_added", target=lid, detail={"role": role})
            return {"ok": True, "lanid": lid, "role": role}

    def change_role(self, actor_token: str, lanid: str, new_role: str) -> dict:
        lid = str(lanid or "").strip().lower()
        if new_role not in VALID_ROLES:
            return {"ok": False, "error": f"invalid role: {new_role}"}
        with self._lock:
            actor, err = self._require_admin(actor_token)
            if err:
                return err
            users = self._load_users()
            rec = users.get(lid)
            if not rec or not rec.get("active", True):
                return {"ok": False, "error": "unknown user"}
            old_role = rec["role"]
            if old_role == ROLE_ADMIN and new_role != ROLE_ADMIN and self._active_admin_count(users) <= 1:
                return {"ok": False, "error": "cannot demote the last admin"}
            rec["role"] = new_role
            self._save_users(users)
            for s in self._sessions.values():
                if s.lanid == lid:
                    s.role = new_role
            self.audit.record(actor.lanid, "role_changed", target=lid, detail={"from": old_role, "to": new_role})
            return {"ok": True, "lanid": lid, "role": new_role}

    def remove_user(self, actor_token: str, lanid: str) -> dict:
        lid = str(lanid or "").strip().lower()
        with self._lock:
            actor, err = self._require_admin(actor_token)
            if err:
                return err
            users = self._load_users()
            rec = users.get(lid)
            if not rec or not rec.get("active", True):
                return {"ok": False, "error": "unknown user"}
            if rec.get("role") == ROLE_ADMIN and self._active_admin_count(users) <= 1:
                return {"ok": False, "error": "cannot remove the last admin"}
            rec["active"] = False
            self._save_users(users)
            ended = self.end_user_sessions(lid)
            self.audit.record(actor.lanid, "user_removed", target=lid, detail={"sessions_ended": ended})
            return {"ok": True, "lanid": lid, "sessions_ended": ended}
