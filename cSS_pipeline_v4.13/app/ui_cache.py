"""Screen-speed caches (2026-12-02, GUI slowness investigation). Nothing here changes a result: each cache returns exactly what the
uncached call would return, and only skips work whose inputs have not changed.

Measured on a clone of the user's project (117 studies; review/ and work/ ~2,270 files each):
  Anatomy QC 28-35 s (every NIfTI of every study fully decompressed on each visit), Percival / Dashboard 8-9 s (the Training-Center
  selection computed 5x per visit, ~2 s each), Settings 5 s (folder sizes walked twice, diskutil twice), Study Manager 2 s, +0.4 s on
  every screen (diskutil in the eject check). Root causes shared by most of them: glob.glob('review/<ID>_*') lists the WHOLE flat
  folder for each study (~1 million names per screen), and review files were re-hashed in full on every request.

1. fast_glob    - glob.glob for simple patterns (wildcards in the last path part only) from a sorted directory listing, re-listed when
                  the directory's mtime changes; a directory changed within SETTLE_S seconds is always listed fresh (coarse exFAT
                  timestamps). Anything else (**, recursive, wildcards in a directory part, hidden-file rules) -> the real glob.
2. stat_memo    - remembers a per-file result (sha256, header readability) under (size, mtime_ns, ctime_ns, inode); only for files whose
                  mtime is older than SETTLE_S, so a rewrite within the same clock tick can never reuse an old answer.
3. coalesce     - concurrent identical calls share one computation; the answer is reused for at most `ttl` seconds and never across a
                  POST (bump() is called before and after every POST) or a change of `key()`.
"""
import copy
import fnmatch
import glob as _glob
import os
import threading
import time
from bisect import bisect_left

SETTLE_S = 3.0
_real_glob = _glob.glob
_DIRS = {}                  # dir -> (mtime_ns, sorted names)
_DLOCK = threading.Lock()
_MAGIC = set("*?[")
STATS = dict(glob_fast=0, glob_real=0, memo_hit=0, memo_miss=0, co_hit=0, co_miss=0)


def _listing(d):
    try: st = os.stat(d)
    except OSError: return None
    fresh = time.time() - st.st_mtime < SETTLE_S
    with _DLOCK:
        c = _DIRS.get(d)
        if c and c[0] == st.st_mtime_ns and not fresh: return c[1]
    try: names = sorted(os.listdir(d))
    except OSError: return None
    if not fresh:
        with _DLOCK:
            _DIRS[d] = (st.st_mtime_ns, names)
            if len(_DIRS) > 4000: _DIRS.clear()
    return names


def fast_glob(pathname, *, root_dir=None, dir_fd=None, recursive=False, include_hidden=False):
    p = os.fspath(pathname)
    if root_dir is not None or dir_fd is not None or recursive or include_hidden or isinstance(p, bytes):
        STATS["glob_real"] += 1; return _real_glob(pathname, root_dir=root_dir, dir_fd=dir_fd, recursive=recursive, include_hidden=include_hidden)
    d, pat = os.path.split(p)
    if not pat or "**" in p or _MAGIC & set(d) or not (_MAGIC & set(pat)):
        STATS["glob_real"] += 1; return _real_glob(pathname)
    names = _listing(d or os.curdir)
    if names is None: return []
    lit = pat[:min([pat.find(ch) for ch in "*?[" if ch in pat])]
    i = bisect_left(names, lit) if lit else 0
    out = []
    hidden_ok = pat.startswith(".")
    for n in names[i:]:
        if lit and not n.startswith(lit): break
        if n.startswith(".") and not hidden_ok: continue
        if fnmatch.fnmatchcase(n, pat): out.append(os.path.join(d, n) if d else n)      # = glob on POSIX (normcase is the identity)
    STATS["glob_fast"] += 1
    return out


_INSTALLED = [False]


def install():
    """replace glob.glob process-wide (the app process only; pipeline subprocesses are unaffected)"""
    if not _INSTALLED[0]:
        _glob.glob = fast_glob; _INSTALLED[0] = True


_MEMO = {}
_MLOCK = threading.Lock()
_PERSIST = {}               # kind -> dict(path, dirty, t) : positive answers kept across app restarts (persist())


def persist(kind, path):
    """keep `kind` answers that are True in `path` (JSON, per file: size, mtime_ns, ctime_ns, inode). A file whose state changed is
    checked again exactly as before; only unchanged files skip the check after a restart."""
    import json
    _PERSIST[kind] = dict(path=path, dirty=False, t=time.time())
    try:
        with open(path) as f: d = json.load(f)
        with _MLOCK:
            for fp, v in (d.get("files") or {}).items():
                if isinstance(v, list) and len(v) == 4: _MEMO.setdefault((kind, fp), (tuple(v), True))
    except (OSError, ValueError): pass


def flush(min_gap_s=2.0):
    """write dirty persisted kinds (atomic replace); cheap when nothing changed"""
    import json
    for kind, P in list(_PERSIST.items()):
        if not P["dirty"] or time.time() - P["t"] < min_gap_s: continue
        with _MLOCK:
            files = {k[1]: list(v[0]) for k, v in _MEMO.items() if k[0] == kind and v[1] is True}
            P["dirty"] = False; P["t"] = time.time()
        try:
            os.makedirs(os.path.dirname(P["path"]), exist_ok=True); tmp = f"{P['path']}.tmp.{os.getpid()}.{threading.get_ident()}"
            with open(tmp, "w") as f: json.dump(dict(schema="percival-ui-cache/1", kind=kind, files=files), f)
            os.replace(tmp, P["path"])
        except OSError: P["dirty"] = True


def stat_memo(kind, path, fn):
    """fn(path) remembered per file state; files changed within SETTLE_S seconds are always recomputed"""
    try: st = os.stat(path)
    except OSError: return fn(path)
    if time.time() - st.st_mtime < SETTLE_S:
        STATS["memo_miss"] += 1; return fn(path)
    k = (kind, path); sig = (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
    with _MLOCK:
        c = _MEMO.get(k)
    if c and c[0] == sig:
        STATS["memo_hit"] += 1; return c[1]
    v = fn(path); STATS["memo_miss"] += 1
    with _MLOCK:
        if len(_MEMO) > 200000: _MEMO.clear()
        _MEMO[k] = (sig, v)
        if kind in _PERSIST and v is True: _PERSIST[kind]["dirty"] = True
    return v


_GEN = [0]
_CO = {}
_COLOCK = threading.Lock()


def bump():
    """a POST is about to change (or has changed) something: no coalesced answer from before it is reused"""
    with _COLOCK: _GEN[0] += 1


def coalesce(name, ttl, fn, key=None):
    k = key() if key else None
    with _COLOCK:
        e = _CO.get(name)
        if e and e["gen"] == _GEN[0] and e["key"] == k and (e["busy"] or time.time() - e["t"] <= ttl):
            ev = e["ev"]; hit = True
        else:
            ev = threading.Event(); e = dict(gen=_GEN[0], key=k, t=0.0, busy=True, ev=ev, val=None, err=None); _CO[name] = e; hit = False
    if hit:
        ev.wait(); STATS["co_hit"] += 1
        if e["err"] is not None: raise e["err"]
        return copy.deepcopy(e["val"])                    # callers may modify their answer
    STATS["co_miss"] += 1
    try: e["val"] = fn()
    except Exception as x: e["err"] = x
    finally:
        e["t"] = time.time(); e["busy"] = False; ev.set()
    if e["err"] is not None:
        with _COLOCK:
            if _CO.get(name) is e: _CO.pop(name, None)
        raise e["err"]
    return copy.deepcopy(e["val"])
