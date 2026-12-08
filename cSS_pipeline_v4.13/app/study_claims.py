"""Per-study claim lock for multi-user review and re-run coordination."""
import threading
import time

import safe_json as SJ
from audit_log import AuditLog
from server_auth import ROLE_ADMIN

CLAIMS_FILE = "study_claims.json"


class StudyClaimManager:
    """Ensures at most one user claims a study at a time, with TTL, heartbeat, and admin force-release."""

    def __init__(self, app_data_dir: str, default_ttl_s: int = 1800, audit: AuditLog | None = None):
        self.app_data_dir = app_data_dir
        self.default_ttl_s = default_ttl_s
        self.audit = audit or AuditLog(app_data_dir)
        self._lock = threading.RLock()

    def _load(self) -> dict[str, dict]:
        data = SJ.load(self.app_data_dir, CLAIMS_FILE, {"claims": {}})
        return dict(data.get("claims") or {})

    def _save(self, claims: dict[str, dict]) -> None:
        SJ.save(self.app_data_dir, CLAIMS_FILE, {"claims": claims})

    def _prune_expired(self, claims: dict[str, dict], now: float) -> bool:
        expired = [k for k, v in claims.items() if float(v.get("expires_at") or 0.0) <= now]
        for k in expired:
            claims.pop(k, None)
        return bool(expired)

    def claim(self, study_code: str, lanid: str, ttl_s: int | None = None) -> dict:
        lid = str(lanid or "").strip().lower()
        if not study_code or not lid:
            return {"ok": False, "error": "study_code and lanid required"}
        ttl = int(ttl_s or self.default_ttl_s)
        now = time.time()
        with self._lock:
            claims = self._load()
            self._prune_expired(claims, now)
            cur = claims.get(study_code)
            if cur and cur.get("claimed_by") != lid:
                return {
                    "ok": False,
                    "error": f"study is claimed by {cur['claimed_by']}",
                    "claimed_by": cur["claimed_by"],
                    "expires_at": cur["expires_at"],
                }
            rec = {
                "study_code": study_code,
                "claimed_by": lid,
                "claimed_at": cur.get("claimed_at", now) if cur else now,
                "heartbeat_at": now,
                "expires_at": now + ttl,
            }
            claims[study_code] = rec
            self._save(claims)
            if not cur:
                self.audit.record(lid, "claim_acquired", target=study_code, detail={"ttl_s": ttl})
            return {"ok": True, **rec}

    def heartbeat(self, study_code: str, lanid: str, ttl_s: int | None = None) -> dict:
        lid = str(lanid or "").strip().lower()
        ttl = int(ttl_s or self.default_ttl_s)
        now = time.time()
        with self._lock:
            claims = self._load()
            self._prune_expired(claims, now)
            cur = claims.get(study_code)
            if not cur or cur.get("claimed_by") != lid:
                return {"ok": False, "error": "not claimed by this user"}
            cur["heartbeat_at"] = now
            cur["expires_at"] = now + ttl
            self._save(claims)
            return {"ok": True, **cur}

    def release(self, study_code: str, lanid: str) -> dict:
        lid = str(lanid or "").strip().lower()
        now = time.time()
        with self._lock:
            claims = self._load()
            self._prune_expired(claims, now)
            cur = claims.get(study_code)
            if not cur:
                return {"ok": True, "released": False}
            if cur.get("claimed_by") != lid:
                return {"ok": False, "error": f"claimed by {cur.get('claimed_by')}"}
            claims.pop(study_code, None)
            self._save(claims)
            self.audit.record(lid, "claim_released", target=study_code)
            return {"ok": True, "released": True}

    def release_all_for_user(self, lanid: str) -> int:
        lid = str(lanid or "").strip().lower()
        now = time.time()
        with self._lock:
            claims = self._load()
            self._prune_expired(claims, now)
            mine = [k for k, v in claims.items() if v.get("claimed_by") == lid]
            for k in mine:
                claims.pop(k, None)
                self.audit.record(lid, "claim_released", target=k, detail={"reason": "logout_or_removed"})
            if mine:
                self._save(claims)
            return len(mine)

    def force_release(self, study_code: str, admin_lanid: str, admin_role: str, reason: str = "") -> dict:
        if admin_role != ROLE_ADMIN:
            return {"ok": False, "error": "admin role required"}
        now = time.time()
        with self._lock:
            claims = self._load()
            self._prune_expired(claims, now)
            prev = claims.pop(study_code, None)
            self._save(claims)
            self.audit.record(
                admin_lanid,
                "claim_force_released",
                target=study_code,
                detail={"previous_owner": prev.get("claimed_by") if prev else "", "reason": reason},
            )
            return {"ok": True, "previous_owner": prev.get("claimed_by") if prev else ""}

    def status(self, study_code: str) -> dict | None:
        now = time.time()
        with self._lock:
            claims = self._load()
            if self._prune_expired(claims, now):
                self._save(claims)
            return claims.get(study_code)

    def all_claims(self) -> dict[str, dict]:
        now = time.time()
        with self._lock:
            claims = self._load()
            if self._prune_expired(claims, now):
                self._save(claims)
            return claims
