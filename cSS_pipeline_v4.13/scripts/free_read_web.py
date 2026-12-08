"""free_read_web.py - P1 WP1: Phase A free-read reviewer (independent whole-scan read, no AI).

A SEPARATE server, not a mode of review_web.py. It never opens a detector, reviewer or Percival file: it loads only the
images (data/<ID>_swi.nii and, when present, work/<ID>_{flair,t1,t2}_swispace.nii.gz). ALBUS candidates, extents, scores,
Percival output, earlier calls and marks, radiologist grades and corrected outlines are therefore not hidden in the page -
they are never read and never sent. Every route not in ROUTES answers 404.

The reader:
  * marks lesions (point / box / pen) in the reviewer's canonical grid (nibabel as_closest_canonical of the SWI), the same
    representation as review/<ID>_missed_by_<name>.csv (plane, slice, points = strokes of [i, j, k]);
  * grades each hemisphere 0 / 1 / 2 or non-assessable (with a reason);
  * signs the attestation per hemisphere.
A submitted read goes through reference_standard/workflow.submit -> schema.validate (grades consistent with marks, every
aid recorded hidden (checklist 2), washout flag, Phase A before Phase B, A1 exams refuse a reader with an earlier read or
the threshold reader). It is appended to <base>/percival/reference_standard/records.jsonl (hash-chained, locked).

Mac-local inputs, never sent to the browser: the reader list (study codes only), the Phase A plan (tiers; used only to
decide which exams a reader may read), the names under which this reader read earlier (to find earlier reads and the
washout), and whether this reader set the detector thresholds.

Usage:
  python scripts/free_read_web.py --base ~/Percival_project --reader R2 --reader-list <phaseA_reader_list.txt> \\
      --plan <phaseA_plan.csv> [--prior-name "<name in review/ file names>" ...] [--threshold-reader] [--port 8850] [--no-browser]
"""
import argparse
import csv
import json
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RS = os.path.join(os.path.dirname(HERE), "reference_audit", "reference_standard")
if RS not in sys.path:
    sys.path.insert(0, RS)
import schema as S  # noqa: E402
import workflow as W  # noqa: E402

TOOL = "free_read_web/1.0"
SEQS = ("swi", "flair", "t1", "t2")
SEQ_LABEL = {"swi": "SWI", "flair": "FLAIR", "t1": "T1", "t2": "T2"}
PROTECTED_PORTS = set(range(8765, 8774)) | {8800, 8830, 8831}
ROUTES = {("GET", "/"), ("GET", "/freeread"), ("GET", "/api/fr/state"), ("GET", "/api/fr/open"), ("GET", "/api/fr/vol"),
          ("GET", "/api/fr/draft"), ("POST", "/api/fr/draft"), ("POST", "/api/fr/submit")}
SHAPES = ("point", "rect", "pen")
PLANES = ("axial", "coronal", "sagittal")
MAX_POINTS = 20000
slug = lambda s: re.sub(r"[^A-Za-z0-9]+", "_", s.strip()).strip("_") or "reviewer"  # noqa: E731  (= review_web.slug)


def _lockbox_mod():
    """P2.2 item 8: the lockbox module (None when the engine is not importable -> no seal can exist for this code path)"""
    try:
        _e = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "unified_engine")
        if _e not in sys.path: sys.path.insert(0, _e)
        from uengine.percival import lockbox as LB
        return LB
    except Exception:
        return None


class Refused(Exception):
    def __init__(self, msg, code=403):
        super().__init__(msg)
        self.code = code


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Session:
    """one reader's free-read session (server side only)"""

    def __init__(self, base, reader, reader_list, plan=None, prior_names=(), threshold_reader=False):
        S._person(reader, "reader")
        if re.search(r"\s", reader) or len(reader) > 24:
            raise S.RecordError("--reader must be a short pseudonymous code (e.g. R2), not a name")
        self.B = os.path.realpath(os.path.expanduser(base))
        self.reader = reader
        with open(reader_list) as f:
            self.studies = [x.strip() for x in f if x.strip() and not x.startswith("#")]
        self.plan = plan
        self.a1 = W.a1_studies(plan) if plan else set()
        self.prior_names = [n for n in prior_names if n]
        self.threshold_reader = bool(threshold_reader)
        self.lock = threading.Lock()
        self.vols = {}
        self.grids = {}

    # ---------------- what this reader may read
    def prior_read(self, sid):
        """(True, washout_days) when review/ holds a file of this reader for this exam (existence / mtime only - never opened)"""
        t = []
        for n in self.prior_names:
            sl = slug(n)
            for f in (f"{sid}_final_{sl}.json", f"{sid}_calls_{sl}.csv", f"{sid}_missed_by_{sl}.csv", f"{sid}_events_{sl}.jsonl"):
                p = os.path.join(self.B, "review", f)
                if os.path.exists(p):
                    t.append(os.path.getmtime(p))
        if not t:
            return False, None
        return True, round((time.time() - max(t)) / 86400.0, 1)

    def allowed(self, sid):
        """the reason is never sent to the browser (it would reveal the tier)"""
        if sid not in self.studies:
            return False
        if sid in self.a1 and (self.threshold_reader or self.prior_read(sid)[0]):
            return False
        return True

    def records(self, sid):
        return [r for r in W.load(self.B) if r.get("study") == sid and r.get("reader") == self.reader]

    def locked(self, sid):
        return any(r.get("phase") == "A" for r in self.records(sid))

    def check(self, sid):
        if not self.allowed(sid):
            raise Refused("this exam is not on your list")
        if any(r.get("phase") == "B" for r in self.records(sid)):
            raise Refused("you already read this exam with candidates (Phase B): a free read is no longer possible")

    # ---------------- images (the only data files opened)
    def grid(self, sid):
        if sid not in self.grids:
            p = os.path.join(self.B, "data", f"{sid}_swi.nii")
            if not os.path.exists(p):
                raise Refused("the images of this exam are not on this Mac", 409)
            nat = nib.load(p)
            can = nib.as_closest_canonical(nat)
            self.grids[sid] = (nat, can)
        return self.grids[sid]

    def seq_path(self, sid, seq):
        return os.path.join(self.B, "data", f"{sid}_swi.nii") if seq == "swi" else os.path.join(self.B, "work", f"{sid}_{seq}_swispace.nii.gz")

    def available(self, sid):
        return [q for q in SEQS if os.path.exists(self.seq_path(sid, q))]

    def lockbox_log(self, sid, what):
        """P2.2 item 8: the blind free-read server is the ONE place a lockbox exam may be opened; every access is logged in the lockbox
        events log (salted exam hash, reader code, action). No seal / not a lockbox exam -> nothing is logged."""
        LB = _lockbox_mod()
        if LB is None or not LB.sealed(self.B):
            return
        try:
            hit = LB.exam_blocked(sid, self.B)                     # P2.2c: by patient too (an exam imported after the seal is logged as well)
        except Exception:
            hit = True
        if hit:
            LB.log_access(self.B, self.reader, sid, what)

    def volume(self, sid, seq):
        if seq not in SEQS or seq not in self.available(sid):
            raise Refused("sequence not available", 404)
        self.lockbox_log(sid, f"volume:{seq}")
        k = (sid, seq)
        if k not in self.vols:
            nat, can = self.grid(sid)
            im = nib.load(self.seq_path(sid, seq))
            if seq == "swi":
                V = can.get_fdata().astype(np.float32)
            elif im.shape[:3] == nat.shape[:3] and np.allclose(im.affine, nat.affine, atol=1e-3):
                V = nib.as_closest_canonical(im).get_fdata().astype(np.float32)
            else:
                from nibabel.processing import resample_from_to
                V = resample_from_to(im, (can.shape[:3], can.affine), order=1).get_fdata().astype(np.float32)
            V = np.nan_to_num(V)
            nz = V[V > 0]
            hi = float(np.percentile(nz, 99.9)) if nz.size else 1.0
            U = np.clip(V / max(hi, 1e-6), 0, 1) * 65535
            u = U[V != 0]
            win = [float(x) for x in (np.percentile(u, [1, 99]) if u.size else (0, 65535))]
            self.vols[k] = (U.astype("<u2"), win)
        return self.vols[k]

    # ---------------- reader-facing payloads (images, geometry and the reader's own work only)
    def state(self):
        rows = []
        for sid in self.studies:
            if not self.allowed(sid):
                continue
            rows.append(dict(study=sid, done=self.locked(sid), draft=os.path.exists(self.draft_path(sid))))
        return dict(tool=TOOL, reader=self.reader, exams=rows, grades=list(S.GRADES), reasons=list(S.NON_ASSESSABLE_REASONS),
                    attestation=S.ATTESTATION, min_confidence=1, max_confidence=5,
                    hidden=["ALBUS candidates", "ALBUS extents", "AI scores", "Percival output", "earlier calls and marks",
                            "radiologist grades", "corrected outlines"])

    def open(self, sid):
        self.check(sid)
        if self.locked(sid):
            raise Refused("your free read of this exam is already submitted and locked", 409)
        nat, can = self.grid(sid)
        V, win = self.volume(sid, "swi")
        shape = [int(x) for x in can.shape[:3]]
        idx = np.argwhere(V > 0)
        c = idx.mean(0).round().astype(int).tolist() if len(idx) else [x // 2 for x in shape]
        d = self.draft(sid)
        if not d.get("started_at"):
            d = dict(d, started_at=now())
            self.save_draft(sid, d, internal=True)
        return dict(study=sid, shape=shape, vox=[float(v) for v in can.header.get_zooms()[:3]], centre=c,
                    midline_i=int(c[0]), seqs=[dict(id=q, label=SEQ_LABEL[q]) for q in self.available(sid)],
                    win=win, orientation="canonical RAS: i left->right, j posterior->anterior, k inferior->superior",
                    draft=dict(lesions=d.get("lesions") or [], hemispheres=d.get("hemispheres") or {}))

    # ---------------- drafts (the reader's own unsubmitted work)
    def draft_path(self, sid):
        return os.path.join(self.B, "percival", "reference_standard", "drafts", slug(self.reader), f"{sid}.json")

    def draft(self, sid):
        p = self.draft_path(sid)
        if not os.path.exists(p):
            return {}
        with open(p) as f:
            return json.load(f)

    def save_draft(self, sid, d, internal=False):
        if not internal:
            self.check(sid)
            if self.locked(sid):
                raise Refused("already submitted and locked", 409)
            old = self.draft(sid)
            d = dict(lesions=clean_lesions(d.get("lesions"), self.grid(sid)[1].shape[:3]), hemispheres=clean_hemis(d.get("hemispheres")),
                     started_at=old.get("started_at") or now(), saved_at=now())
        p = self.draft_path(sid)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, p)
        return dict(ok=True, saved_at=d.get("saved_at"))

    def submit(self, sid, d):
        self.check(sid)
        if self.locked(sid):
            raise Refused("already submitted and locked", 409)
        shape = self.grid(sid)[1].shape[:3]
        dr = self.draft(sid)
        prior, wash = self.prior_read(sid)
        rec = dict(schema=S.SCHEMA, phase="A", study=sid, reader=self.reader, tool=TOOL,
                   lesions=clean_lesions(d.get("lesions"), shape), hemispheres=clean_hemis(d.get("hemispheres")),
                   started_at=dr.get("started_at") or now(), finished_at=now(),
                   conditions=dict({k: False for k in S.PHASE_A_HIDDEN_V2}, checklist=2,
                                   enforced_by="free_read_web: no detector, reviewer or Percival file is opened",
                                   images_offered=self.available(sid)),
                   prior_read_by_same_reader=prior, reader_is_threshold_reader=self.threshold_reader,
                   grid="reviewer canonical (nibabel as_closest_canonical of data/<ID>_swi.nii)")
        if prior:
            rec["washout_days"] = wash
            rec["washout_source"] = "modification time of the reader's latest earlier review file of this exam"
        with self.lock:
            self.lockbox_log(sid, "submit")
            r, flags = W.submit(self.B, rec, plan_path=self.plan if self.plan else None)
        p = self.draft_path(sid)
        if os.path.exists(p):
            os.replace(p, p[:-5] + ".submitted.json")
        return dict(ok=True, locked=True, flags=[f for f in flags if not f.startswith("memory_caveat")])


def clean_lesions(L, shape):
    """the reader's marks, validated: shape, plane, slice, strokes of canonical [i, j, k] inside the image, hemisphere L/R"""
    if not isinstance(L, list):
        return []
    out, n = [], 0
    for i, x in enumerate(L):
        if not isinstance(x, dict):
            raise Refused("invalid mark", 400)
        sh, pl = x.get("shape"), x.get("plane")
        if sh not in SHAPES or pl not in PLANES:
            raise Refused("invalid mark: shape point / rect / pen and plane axial / coronal / sagittal", 400)
        strokes = x.get("points")
        if not isinstance(strokes, list) or not strokes:
            raise Refused("invalid mark: no points", 400)
        st = []
        for s_ in strokes:
            if not isinstance(s_, list):
                raise Refused("invalid mark points", 400)
            q = []
            for p in s_:
                if not (isinstance(p, list) and len(p) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in p)):
                    raise Refused("invalid mark points", 400)
                if any(v < -0.5 or v > shape[a] - 0.5 for a, v in enumerate(p)):
                    raise Refused("mark outside the image", 400)
                q.append([round(float(v), 2) for v in p])
            n += len(q)
            st.append(q)
        if n > MAX_POINTS:
            raise Refused("too many mark points", 400)
        if sh == "rect" and sum(len(s_) for s_ in st) != 2:
            raise Refused("a box needs exactly two corners", 400)
        h = x.get("hemisphere")
        if h not in S.HEMIS:
            raise Refused("every mark needs hemisphere L or R", 400)
        allp = np.array([p for s_ in st for p in s_])
        c = allp.mean(0)
        conf = x.get("confidence")
        if conf is not None and conf not in (1, 2, 3, 4, 5):
            raise Refused("mark confidence must be 1-5 or empty", 400)
        ax = {"axial": 2, "coronal": 1, "sagittal": 0}[pl]
        sl = x.get("slice")
        sl = int(round(float(c[ax]))) if not isinstance(sl, (int, float)) or isinstance(sl, bool) else int(sl)
        out.append(dict(id=i + 1, hemisphere=h, shape=sh, plane=pl, slice=sl,
                        points=st, can_i=round(float(c[0]), 2), can_j=round(float(c[1]), 2), can_k=round(float(c[2]), 2),
                        confidence=conf, comment=str(x.get("comment") or "")[:300]))
    return out


def clean_hemis(H):
    out = {}
    if not isinstance(H, dict):
        return out
    for h in S.HEMIS:
        b = H.get(h)
        if not isinstance(b, dict):
            continue
        st = b.get("state")
        blk = dict(state=st, attested=b.get("attested") is True)
        if st == "graded":
            g = b.get("grade")
            blk["grade"] = int(g) if isinstance(g, (int, float)) and not isinstance(g, bool) and float(g).is_integer() else g
        elif st == "non_assessable":
            blk["grade"] = None
            blk["reason"] = b.get("reason")
            if b.get("reason") == "other":
                blk["reason_text"] = str(b.get("reason_text") or "")[:300]
        c = b.get("confidence")
        blk["confidence"] = c if c in (1, 2, 3, 4, 5) else None
        out[h] = blk
    return out


SESSION = [None]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json", code=200):
        if not isinstance(body, (bytes, bytearray, memoryview)):
            body = json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def _fail(self, e):
        if isinstance(e, Refused):
            return self._send(dict(error=str(e)), code=e.code)
        if isinstance(e, S.RecordError):
            return self._send(dict(error="not accepted: " + str(e)), code=400)
        sys.stderr.write(f"[free-read] {type(e).__name__}\n")
        return self._send(dict(error="the request could not be completed"), code=500)

    def do_GET(self):
        if not self._host_ok():
            return self._send(dict(error="forbidden host"), code=403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if ("GET", u.path) not in ROUTES:
            return self._send(dict(error="not found"), code=404)
        s = SESSION[0]
        try:
            if u.path in ("/", "/freeread"):
                with open(os.path.join(HERE, "free_read.html"), "rb") as f:
                    return self._send(f.read(), "text/html; charset=utf-8")
            if u.path == "/api/fr/state":
                return self._send(s.state())
            sid = q.get("study", "")
            if u.path == "/api/fr/open":
                return self._send(s.open(sid))
            if u.path == "/api/fr/vol":
                s.check(sid)
                if s.locked(sid):
                    raise Refused("already submitted and locked", 409)
                return self._send(s.volume(sid, q.get("seq", "swi"))[0].tobytes(order="F"), "application/octet-stream")
            if u.path == "/api/fr/draft":
                s.check(sid)
                d = s.draft(sid)
                return self._send(dict(lesions=d.get("lesions") or [], hemispheres=d.get("hemispheres") or {}))
        except Exception as e:  # noqa: BLE001
            return self._fail(e)
        return self._send(dict(error="not found"), code=404)

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-CSS") != "1":
            return self._send(dict(error="forbidden"), code=403)
        u = urlparse(self.path)
        if ("POST", u.path) not in ROUTES:
            return self._send(dict(error="not found"), code=404)
        s = SESSION[0]
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 8_000_000:
                raise Refused("request too large", 413)
            d = json.loads(self.rfile.read(n) or b"{}")
            sid = str(d.get("study", ""))
            if u.path == "/api/fr/draft":
                return self._send(s.save_draft(sid, d))
            if u.path == "/api/fr/submit":
                return self._send(s.submit(sid, d))
        except Exception as e:  # noqa: BLE001
            return self._fail(e)
        return self._send(dict(error="not found"), code=404)


def serve(session, port=8850, host="127.0.0.1"):
    SESSION[0] = session
    for p in range(port, port + 40) if port else [0]:
        if p in PROTECTED_PORTS:
            continue
        try:
            return ThreadingHTTPServer((host, p), H)
        except OSError:
            continue
    raise SystemExit(f"no free port from {port}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--reader", required=True)
    ap.add_argument("--reader-list", required=True)
    ap.add_argument("--plan", default="")
    ap.add_argument("--prior-name", action="append", default=[])
    ap.add_argument("--threshold-reader", action="store_true")
    ap.add_argument("--port", type=int, default=8850)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    if a.port in PROTECTED_PORTS:
        sys.exit(f"port {a.port} is reserved for other Percival windows")
    s = Session(a.base, a.reader, a.reader_list, a.plan or None, a.prior_name, a.threshold_reader)
    srv = serve(s, a.port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/freeread"
    print(f"Phase A free read for reader {a.reader}: {url}  (this computer only; no AI output is served; Ctrl+C to stop)", flush=True)
    if not a.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped; drafts were saved as you went; submitted reads are locked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
