"""lockbox.py - P0.5 sealed final-evaluation cohort (Phase 2 blueprint section N.2). Additive and INERT until a lockbox is sealed.

Separates three things that the historical "locked test group" mixed:
  * development       - training, model selection, nested CV (unchanged);
  * internal validation - the historical test group (split v00x partition "test"): consulted for v001, v002 and v003, so it
                        can no longer serve as an independent final evaluation. It is NOT relabelled on disk; this module only
                        reports its status (historical_test_status);
  * lockbox           - a NEW, sealed cohort defined before collection (plan hash), whose patients are stored only as salted
                        hashes. Ordinary training cycles, nested CV and Shadow / NOX-37 experiments refuse any row of a
                        lockbox patient (assert_no_lockbox). A lockbox evaluation must be authorised once per plan, with a
                        frozen model hash, a named person and the typed phrase; a second authorisation for the same plan is
                        refused. Every action is appended to an event log.

Layout (<CSS_BASE>/percival/lockbox/):
  salt.key        random salt (separate file; keep it with the identity vault backups, never in git)
  sealed.json     schema, plan_sha256, patient_hashes (sha256(salt|patient)), n_patients, sealed_at, sealed_by, reason
  events.jsonl    append-only: sealed / violation_refused / evaluation_authorized / evaluation_refused

Without sealed.json every function is a no-op (backward compatible: production behaviour is unchanged).
Rollback: delete nothing - remove the guard call from meta.train_cycle (one line) or move sealed.json aside.
"""
import hashlib
import json
import os
import secrets
import time

SCHEMA = "percival-lockbox/1.0"
CONFIRM = "SEAL LOCKBOX"
EVAL_CONFIRM = "OPEN LOCKBOX ONCE"
AUTOMATED = {"", "auto", "automatic", "system", "percival", "shadow", "claude", "ai", "test"}


class LockboxViolation(PermissionError):
    """a lockbox patient reached a development / Shadow code path, or an evaluation was not authorised"""


def _base(base=None):
    return base or os.environ.get("CSS_BASE") or ""


def _dir(base=None):
    b = _base(base)
    return os.path.join(b, "percival", "lockbox") if b else ""


def _event(base, kind, **kw):
    d = _dir(base)
    if not d:
        return
    os.makedirs(d, exist_ok=True)
    rec = dict(kind=kind, at=time.strftime("%Y-%m-%d %H:%M:%S"), **kw)
    with open(os.path.join(d, "events.jsonl"), "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def events(base=None):
    p = os.path.join(_dir(base), "events.jsonl") if _dir(base) else ""
    if not p or not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


def _salt(base, create=False):
    p = os.path.join(_dir(base), "salt.key")
    if os.path.exists(p):
        with open(p) as f:
            return f.read().strip()
    if not create:
        return None
    os.makedirs(_dir(base), exist_ok=True)
    s = secrets.token_hex(16)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(s)
    return s


def _ph(salt, patient):
    return hashlib.sha256(f"{salt}|{patient}".encode()).hexdigest()


def file_sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sealed(base=None):
    """the sealed record or None (no lockbox -> every guard is inert)"""
    d = _dir(base)
    p = os.path.join(d, "sealed.json") if d else ""
    if not p or not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def seal(patients, plan_path, by, reason, confirm, base=None, development_patients=(), extra=None):
    """seal a lockbox cohort. Refuses: no plan file, automated / unnamed actor, no reason, wrong phrase, an existing seal,
    or any patient that is already a development patient (it must never have been trained on)."""
    if confirm != CONFIRM:
        raise LockboxViolation(f"type exactly '{CONFIRM}'")
    if str(by or "").strip().lower() in AUTOMATED or not str(reason or "").strip():
        raise LockboxViolation("a named person and a reason are required")
    if not plan_path or not os.path.isfile(plan_path):
        raise LockboxViolation("a pre-registered evaluation plan file is required (its sha256 is sealed with the cohort)")
    if sealed(base):
        raise LockboxViolation("a lockbox is already sealed - a new cohort needs a new plan and a deliberate archive of the old seal")
    pts = sorted({str(p) for p in patients if str(p).strip()})
    if not pts:
        raise LockboxViolation("no patients")
    dev = {str(p) for p in development_patients}
    clash = [p for p in pts if p in dev]
    if clash:
        raise LockboxViolation(f"{len(clash)} patient(s) are already development patients - a lockbox patient must never have been trained on")
    s = _salt(base, create=True)
    rec = dict(schema=SCHEMA, plan_sha256=file_sha256(plan_path), plan_file=os.path.basename(plan_path), patient_hashes=sorted(_ph(s, p) for p in pts),
               n_patients=len(pts), sealed_at=time.strftime("%Y-%m-%d %H:%M:%S"), sealed_by=str(by).strip(), reason=str(reason).strip(),
               **(extra(s) if callable(extra) else (extra or {})))                  # P2.2 item 7: selection record (salted, no identifiers)
    p = os.path.join(_dir(base), "sealed.json")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f, indent=1)
    _event(base, "sealed", plan_sha256=rec["plan_sha256"], n_patients=rec["n_patients"], by=rec["sealed_by"])
    return rec


def is_lockbox_study(code, base=None):
    """P2.2 item 8: is this study code an exam of a sealed lockbox patient? (sealed.json exam_hashes; no seal or an older seal -> False)"""
    S = sealed(base)
    if not S or not S.get("exam_hashes"):
        return False
    s = _salt(base)
    return bool(s) and _ph(s, "exam:" + str(code)) in set(S["exam_hashes"])


def log_access(base, who, code, what):
    """P2.2 item 8: every access of the blind free-read server to a lockbox exam, in the lockbox events log (code as a salted hash)"""
    s = _salt(base)
    _event(base, "free_read_access", who=str(who or ""), what=str(what or ""), exam_hash=_ph(s, "exam:" + str(code)) if s else None)


_REG = {}
def _registry_index(base):
    """{study code (file_key) or study uuid: patient uuid} from the identity REGISTRY (no identifiers; never the vault), re-read on change"""
    p = os.path.join(_base(base), "app_data", "identity", "registry.json")
    st = os.stat(p); key = (p, st.st_mtime_ns, st.st_size)
    if _REG.get("key") != key:
        with open(p) as f: R = json.load(f)
        idx = {}
        for u, x in (R.get("studies") or {}).items():
            if x.get("retired"): continue
            idx[u] = x.get("patient_uuid")
            if x.get("file_key"): idx[x["file_key"]] = x.get("patient_uuid")
            if x.get("deid_code"): idx.setdefault(x["deid_code"], x.get("patient_uuid"))
        _REG.update(key=key, idx=idx)
    return _REG["idx"]


def exam_blocked(code, base=None):
    """P2.2b: is this study (code or registry study uuid) an exam of a sealed lockbox PATIENT? By the sealed exam hash OR by the patient
    record, so exams imported for a lockbox patient after the seal are covered (every import writes a registry record). No seal -> False.
    A code without a registry record is not a lockbox exam (e.g. a study being imported); any failing check -> True (fail closed)."""
    if not sealed(base): return False
    try:
        if is_lockbox_study(code, base): return True
        pat = _registry_index(base).get(str(code))
        return bool(pat) and bool(is_lockbox(pat, base))
    except Exception:
        return True


def blocked_codes(codes, base=None):
    """the subset of codes that exam_blocked refuses (empty without a seal)"""
    if not sealed(base): return set()
    return {c for c in codes if exam_blocked(c, base)}


def is_lockbox(patient, base=None, _cache={}):
    S = sealed(base)
    if not S:
        return False
    s = _salt(base)
    return bool(s) and _ph(s, str(patient)) in set(S.get("patient_hashes") or [])


def assert_no_lockbox(rows, context, base=None):
    """guard for training cycles, nested CV, Shadow / NOX-37 experiments. No sealed lockbox -> returns immediately."""
    S = sealed(base)
    if not S:
        return 0
    s = _salt(base)
    H = set(S.get("patient_hashes") or [])
    hit = sorted({str(r.get("patient")) for r in rows if r.get("patient") is not None and _ph(s, str(r.get("patient"))) in H})
    if hit:
        _event(base, "violation_refused", context=context, n_patients=len(hit), n_rows=sum(1 for r in rows if str(r.get("patient")) in set(hit)))
        raise LockboxViolation(f"{context}: {len(hit)} lockbox patient(s) in the rows - refused (the lockbox is for one authorised final evaluation only)")
    return 0


def filter_out_lockbox(rows, base=None):
    """for gather-style callers that want to drop lockbox rows instead of failing"""
    S = sealed(base)
    if not S:
        return list(rows)
    s = _salt(base)
    H = set(S.get("patient_hashes") or [])
    return [r for r in rows if _ph(s, str(r.get("patient"))) not in H]


def authorize_evaluation(model_hash, plan_path, by, reason, confirm, base=None):
    """one-time authorisation of the final lockbox evaluation for the sealed plan. Refuses: no seal, plan hash mismatch,
    missing frozen model hash, unnamed actor, wrong phrase, or an earlier authorisation for the same plan."""
    S = sealed(base)
    def refuse(why):
        _event(base, "evaluation_refused", why=why, model_hash=model_hash, by=by)
        raise LockboxViolation(why)
    if not S:
        refuse("no sealed lockbox")
    if confirm != EVAL_CONFIRM:
        refuse(f"type exactly '{EVAL_CONFIRM}'")
    if str(by or "").strip().lower() in AUTOMATED or not str(reason or "").strip():
        refuse("a named person and a reason are required")
    if not model_hash or len(str(model_hash)) < 12:
        refuse("a frozen model hash is required")
    if not plan_path or not os.path.isfile(plan_path) or file_sha256(plan_path) != S["plan_sha256"]:
        refuse("the evaluation plan does not match the sealed plan (sha256)")
    if any(e.get("kind") == "evaluation_authorized" and e.get("plan_sha256") == S["plan_sha256"] for e in events(base)):
        refuse("the lockbox was already opened for this plan - it is spent; a new sealed cohort is needed")
    rec = dict(plan_sha256=S["plan_sha256"], model_hash=str(model_hash), by=str(by).strip(), reason=str(reason).strip(), n_patients=S["n_patients"])
    _event(base, "evaluation_authorized", **rec)
    return rec


def historical_test_status(consultations, sealed_record=None):
    """classification of the historical 'locked test group' from its consultation log (percival/split/test_consultations.jsonl).
    Nothing is relabelled on disk."""
    n = len(consultations or [])
    digests = sorted({c.get("test_digest") for c in consultations or []})
    if n == 0:
        return dict(status="unconsulted test partition", n_consultations=0,
                    note="still not a lockbox: it was not defined by a pre-registered plan before collection")
    return dict(status="internal validation", n_consultations=n, digests=digests,
                versions=[c.get("version") for c in consultations],
                reasons=["consulted for more than one model version" if n > 1 else "consulted for a model version",
                         "composition changed by outcome-dependent balancing (split.balance)",
                         "not defined by a pre-registered plan before collection"],
                note="use as early-warning internal validation; final claims need the sealed lockbox" + ("" if sealed_record else " (none sealed yet)"))
