"""Append-only audit log for Percival Server mode.

Records who, what, when for logins, logouts, failed logins, user/role changes,
reviews, marks, exports, training starts, identity reveals, and study claims.
Never records passwords, MRNs, patient names, or accessions.
"""
import datetime
import json
import os
import threading

_SENSITIVE_KEYS = frozenset({
    "password", "passwd", "secret", "token", "hash", "password_hash",
    "mrn", "patient_name", "name", "accession", "dob",
})

EVENT_TYPES = frozenset({
    "login",
    "logout",
    "failed_login",
    "password_changed",
    "user_added",
    "user_removed",
    "role_changed",
    "review_saved",
    "mark_saved",
    "export",
    "training_started",
    "identity_revealed",
    "claim_acquired",
    "claim_released",
    "claim_force_released",
})


def _sanitize_detail(detail: dict | None) -> dict:
    if not detail:
        return {}
    out = {}
    for k, v in detail.items():
        kl = str(k).lower()
        if kl in _SENSITIVE_KEYS:
            continue
        out[str(k)] = v
    return out


class AuditLog:
    """Thread-safe, append-only JSONL audit log."""

    def __init__(self, app_data_dir: str, filename: str = "audit_log.jsonl"):
        self.app_data_dir = app_data_dir
        self.path = os.path.join(app_data_dir, filename)
        self._lock = threading.RLock()

    def record(self, who: str, what: str, target: str = "", detail: dict | None = None) -> dict:
        entry = {
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "who": str(who or "system"),
            "what": str(what),
            "target": str(target or ""),
            "detail": _sanitize_detail(detail),
        }
        line = json.dumps(entry, separators=(",", ":"), default=str) + "\n"
        with self._lock:
            os.makedirs(self.app_data_dir, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
        return entry

    def read_recent(self, limit: int = 200) -> list[dict]:
        with self._lock:
            if not os.path.isfile(self.path):
                return []
            with open(self.path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        out = []
        for ln in lines[-max(1, int(limit)):]:
            if not ln.strip():
                continue
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
        return out
