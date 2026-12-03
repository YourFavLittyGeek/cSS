"""schema.py - P0.6 expert reference-standard records (Phase A free read / Phase B candidate-assisted / adjudication).

Pure functions, no I/O. Nothing here creates a label: records are produced only by a named human reader; this module
only checks them and derives what a set of records supports.

Principles enforced in code:
  * missing is NOT negative: a hemisphere without a valid record is "missing", never grade 0;
  * "non_assessable" is its own state (with a reason), never 0;
  * a Phase A read is valid only when ALBUS candidates, AI scores, the earlier read and the radiologist grade were all
    hidden, and the reader attests it per hemisphere;
  * an exam marked requires_reader_without_prior_read (A1; set from the Mac-local plan) refuses a Phase A by a reader with an
    earlier read of it or by the threshold reader (R1): R2 is required (P1, owner decision 2026-12-03);
  * a Phase B read (candidate-assisted) is never an independent reference, and for the same reader and exam it must
    come after that reader's locked Phase A read;
  * the historical 117 validation reads are represented only as LEGACY candidate-assisted records (in memory, derived
    from ID_final_<reader>.json; never written back);
  * corrected ALBUS outlines are "expert-corrected AI segmentations", not independent segmentations.

Grade scale per hemisphere = the project's cSS multifocality score: 0 none; 1 one sulcus or <= 3 immediately adjacent
sulci; 2 >= 2 non-adjacent or > 3 adjacent sulci.
"""
import hashlib
import json

SCHEMA = "percival-refstd/1.0"
HEMIS = ("L", "R")
GRADES = (0, 1, 2)
STATES = ("graded", "non_assessable")
NON_ASSESSABLE_REASONS = ("motion", "susceptibility_artifact", "incomplete_coverage", "wrong_sequence", "image_corrupt",
                          "registration_or_display_problem", "other")
PHASE_A_HIDDEN = ("albus_candidates_visible", "ai_score_visible", "prior_read_visible", "radiologist_grade_visible",
                  "corrected_outlines_visible")
# P1 (2026-12-03) checklist 2, required when conditions.checklist == 2 (the free-read reviewer writes it); records without it keep the
# original checklist, so no stored record changes meaning
PHASE_A_HIDDEN_V2 = PHASE_A_HIDDEN + ("albus_extent_visible", "percival_output_visible", "earlier_calls_or_marks_visible")
AUTOMATED = {"", "auto", "automatic", "system", "percival", "albus", "nox", "lumos", "shadow", "claude", "ai", "model", "test"}
MIN_WASHOUT_DAYS = 28            # PROJECT HEURISTIC, not a standard: same reader re-reading an exam below this is recorded but flagged (memory)
ATTESTATION = ("I read this hemisphere without seeing ALBUS candidates, AI scores, corrected outlines, the radiologist "
               "grade or any earlier read of this exam.")

LEVELS = (  # strongest first
    "independent_adjudicated",       # >= 2 Phase A reads, adjudicated or concordant
    "independent_single_reader",     # one valid Phase A read (washout met or different reader)
    "independent_memory_caveat",     # Phase A by a reader who read the exam earlier, washout < MIN_WASHOUT_DAYS
    "candidate_assisted_adjudicated",
    "candidate_assisted",            # Phase B or the LEGACY validation read
    "missing",
)


class RecordError(ValueError):
    pass


def canonical(rec):
    """sha256 of the record without its own hash field (the lock)"""
    r = {k: v for k, v in rec.items() if k not in ("record_sha256", "prev_sha256")}
    return hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _person(x, what):
    if str(x or "").strip().lower() in AUTOMATED:
        raise RecordError(f"{what}: a named human reader code is required (automated / empty actors are refused)")


def _hemi_block(h, block, lesions, phase):
    if not isinstance(block, dict):
        raise RecordError(f"hemisphere {h}: missing (missing is not negative - record a grade or non_assessable)")
    st = block.get("state")
    if st not in STATES:
        raise RecordError(f"hemisphere {h}: state must be one of {STATES}")
    g = block.get("grade")
    n_les = sum(1 for x in lesions if x.get("hemisphere") == h)
    if st == "graded":
        if g not in GRADES or isinstance(g, bool):
            raise RecordError(f"hemisphere {h}: grade must be 0, 1 or 2")
        if g > 0 and n_les == 0:
            raise RecordError(f"hemisphere {h}: grade {g} needs at least one localised lesion mark")
        if g == 0 and n_les > 0:
            raise RecordError(f"hemisphere {h}: grade 0 with {n_les} lesion mark(s) - inconsistent")
    else:
        if g is not None:
            raise RecordError(f"hemisphere {h}: non_assessable must not carry a grade (it is not 0)")
        if block.get("reason") not in NON_ASSESSABLE_REASONS:
            raise RecordError(f"hemisphere {h}: non_assessable needs a reason from {NON_ASSESSABLE_REASONS}")
    if phase == "A" and block.get("attested") is not True:
        raise RecordError(f"hemisphere {h}: the Phase A attestation was not given")
    c = block.get("confidence")
    if c is not None and c not in (1, 2, 3, 4, 5):
        raise RecordError(f"hemisphere {h}: confidence must be 1-5 or absent (absent is recorded as missing, not 3)")


def _lesions(lesions):
    if not isinstance(lesions, list):
        raise RecordError("lesions must be a list")
    ids = set()
    for x in lesions:
        if x.get("hemisphere") not in HEMIS:
            raise RecordError("every lesion needs hemisphere L or R")
        if not (x.get("mask_file") or x.get("points")):
            raise RecordError("every lesion needs a drawn location (points or mask_file)")
        if x.get("id") in ids:
            raise RecordError(f"duplicate lesion id {x.get('id')}")
        ids.add(x.get("id"))


def validate(rec):
    """raise RecordError if the record is not acceptable; return the list of non-fatal flags"""
    if rec.get("schema") != SCHEMA:
        raise RecordError(f"schema must be {SCHEMA}")
    ph = rec.get("phase")
    if ph not in ("A", "B", "ADJ", "LEGACY"):
        raise RecordError("phase must be A, B or ADJ (LEGACY is derived in memory only)")
    if not rec.get("study"):
        raise RecordError("study code required")
    flags = []
    if ph in ("A", "B", "LEGACY"):
        _person(rec.get("reader"), "reader")
        les = rec.get("lesions") or []
        _lesions(les)
        hem = rec.get("hemispheres") or {}
        for h in HEMIS:
            _hemi_block(h, hem.get(h), les, ph)
        if not rec.get("finished_at") or not rec.get("started_at") or str(rec["finished_at"]) < str(rec["started_at"]):
            raise RecordError("started_at and finished_at are required (finished_at >= started_at)")
    if ph == "A":
        cond = rec.get("conditions") or {}
        need = PHASE_A_HIDDEN_V2 if cond.get("checklist") == 2 else PHASE_A_HIDDEN
        shown = [k for k in need if cond.get(k) is not False]
        if shown:
            raise RecordError(f"not a free read: {shown} must be recorded as false (hidden)")
        if rec.get("prior_read_by_same_reader"):
            w = rec.get("washout_days")
            if not isinstance(w, (int, float)):
                raise RecordError("the reader read this exam before: washout_days is required")
            if w < MIN_WASHOUT_DAYS:
                flags.append(f"memory_caveat: washout {w} d < {MIN_WASHOUT_DAYS} d")
        # P1: exams that need a reader without an earlier read (A1; set by workflow.submit from the Mac-local plan, never by the reader)
        if rec.get("requires_reader_without_prior_read") and (rec.get("prior_read_by_same_reader") or rec.get("reader_is_threshold_reader")):
            raise RecordError("this exam needs a Phase A reader who has not read it before and did not set the detector thresholds (R2)")
    if ph == "B":
        if not rec.get("phase_a_sha256"):
            flags.append("no_phase_a_by_this_reader: candidate-assisted only")
        for c in rec.get("candidate_calls") or []:
            if "cand_id" not in c or not c.get("call"):
                raise RecordError("candidate_calls need cand_id and call")
    if ph == "ADJ":
        _person(rec.get("adjudicator"), "adjudicator")
        if not rec.get("input_sha256") or len(rec["input_sha256"]) < 2:
            raise RecordError("adjudication needs the hashes of >= 2 input reads")
        if rec.get("adjudicator") in (rec.get("input_readers") or []) and rec.get("basis") != "consensus":
            raise RecordError("the adjudicator read this exam: use basis 'consensus' or a different adjudicator")
        hem = rec.get("hemispheres") or {}
        for h in HEMIS:
            b = hem.get(h)
            if not isinstance(b, dict) or b.get("state") not in STATES:
                raise RecordError(f"adjudication hemisphere {h}: state required")
            if b["state"] == "graded" and b.get("grade") not in GRADES:
                raise RecordError(f"adjudication hemisphere {h}: grade 0-2 required")
            if b["state"] == "non_assessable" and b.get("grade") is not None:
                raise RecordError(f"adjudication hemisphere {h}: non_assessable carries no grade")
    if rec.get("record_sha256") and rec["record_sha256"] != canonical(rec):
        raise RecordError("record_sha256 does not match the content (record changed after locking)")
    return flags


def check_sequence(records):
    """order rules across records of ONE study: Phase B of a reader must follow that reader's Phase A (if any) and
    reference its hash; a Phase A started after the same reader's Phase B is not a free read."""
    recs = sorted(records, key=lambda r: str(r.get("started_at") or ""))
    errs = []
    a_of = {}
    for r in recs:
        if r.get("phase") == "A":
            if any(x.get("phase") == "B" and x.get("reader") == r.get("reader") and str(x.get("started_at")) < str(r.get("started_at"))
                   for x in recs):
                errs.append(f"{r.get('reader')}: Phase A after this reader's Phase B - not a free read")
            a_of.setdefault(r.get("reader"), r)
    for r in recs:
        if r.get("phase") == "B" and r.get("reader") in a_of:
            a = a_of[r["reader"]]
            if str(r.get("started_at")) < str(a.get("finished_at")):
                errs.append(f"{r.get('reader')}: Phase B started before the Phase A read was finished")
            if r.get("phase_a_sha256") != a.get("record_sha256"):
                errs.append(f"{r.get('reader')}: Phase B does not reference the locked Phase A hash")
    return errs


def legacy_from_final(study, reader, final):
    """in-memory LEGACY record from a historical ID_final_<reader>.json (candidate-assisted validation read).
    Hemisphere grades come from reviewer_score.L_score / R_score - computed by score_css from the reader's accepted
    candidates, NOT graded directly by the reader; a missing score stays missing (never 0). Never written to disk."""
    hem = {}
    sc = (final or {}).get("reviewer_score") or final or {}
    for h in HEMIS:
        v = sc.get(f"{h}_score")
        hem[h] = dict(state="graded", grade=int(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) in GRADES else None
    return dict(schema=SCHEMA, phase="LEGACY", study=study, reader=reader, hemispheres=hem,
                source="historical candidate-assisted validation read", ai_visible=(final or {}).get("ai_visible"),
                grade_origin="computed by score_css from the accepted candidates (" + str(sc.get("scoring_method") or "method not recorded")
                             + "), not a direct hemisphere grade by the reader")


def _value(b):
    if not isinstance(b, dict):
        return None
    return ("NA", b.get("reason")) if b.get("state") == "non_assessable" else ("G", b.get("grade"))


def reference_label(records):
    """per-hemisphere reference for ONE study from its records. Returns {L: {...}, R: {...}} with value
    (grade | 'non_assessable' | None), level (LEVELS) and the hashes used. Invalid records are ignored (listed)."""
    valid, ignored = [], []
    for r in records:
        try:
            fl = validate(r) if r.get("phase") != "LEGACY" else []
            valid.append((r, fl))
        except RecordError as e:
            ignored.append(dict(sha=r.get("record_sha256"), why=str(e)))
    seq = check_sequence([r for r, _ in valid if r.get("phase") in ("A", "B")])
    bad_a = {e.split(":")[0] for e in seq if "Phase A after" in e}
    out = {}
    for h in HEMIS:
        adj = [r for r, _ in valid if r["phase"] == "ADJ"]
        A = [(r, f) for r, f in valid if r["phase"] == "A" and r.get("reader") not in bad_a]
        cand = [r for r, _ in valid if r["phase"] in ("B", "LEGACY") and isinstance((r.get("hemispheres") or {}).get(h), dict)]
        res = dict(value=None, level="missing", used=[], ignored=ignored, sequence_errors=seq)
        if adj:
            a = sorted(adj, key=lambda r: str(r.get("finished_at") or r.get("started_at") or ""))[-1]
            v = _value(a["hemispheres"][h])
            ins = set(a.get("input_sha256") or [])
            all_a = ins and ins <= {r.get("record_sha256") for r, _ in A}
            res.update(value=v, level="independent_adjudicated" if all_a else "candidate_assisted_adjudicated", used=[a.get("record_sha256")])
        elif A:
            vals = {(r.get("reader")): _value(r["hemispheres"][h]) for r, _ in A}
            distinct = set(vals.values())
            mem = all(any(x.startswith("memory_caveat") for x in f) for _, f in A)
            if len(vals) >= 2 and len(distinct) == 1:
                res.update(value=distinct.pop(), level="independent_adjudicated", used=[r.get("record_sha256") for r, _ in A], basis="concordant")
            elif len(vals) >= 2:
                res.update(value=None, level="missing", used=[r.get("record_sha256") for r, _ in A], needs="adjudication (discordant Phase A reads)")
            else:
                r, f = A[0]
                res.update(value=_value(r["hemispheres"][h]), level="independent_memory_caveat" if mem else "independent_single_reader",
                           used=[r.get("record_sha256")])
        elif cand:
            r = cand[-1]
            res.update(value=_value(r["hemispheres"][h]), level="candidate_assisted", used=[r.get("record_sha256") or "LEGACY"])
        if res["value"] and res["value"][0] == "NA":
            res.update(value="non_assessable", reason=res["value"][1])        # level keeps how it was established
        elif res["value"]:
            res["value"] = res["value"][1]
        out[h] = res
    return out
