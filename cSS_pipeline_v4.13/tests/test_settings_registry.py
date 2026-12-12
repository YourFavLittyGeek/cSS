"""2026-12-12 step 4: scripts/percival_settings.py is the one list of environment settings. This scans every Python file
outside tests/ for reads of the environment (os.environ.get, os.getenv, os.environ[...], "X" in os.environ) and checks
that each name is listed, and that a literal default written at the reader matches the listed one ("" and unset count
as the same). Readers that intentionally differ are named below with the reason. Also checks the one version number.
Isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
import percival_settings as PS  # noqa: E402

# (name, file): why this reader's default differs from the listed one
DIFFERENT = {
    ("CSS_BASE", "morph_v513/figures.py"): "figure script: no default folder, it must be given",
}


def _is_environ(n):
    return isinstance(n, ast.Attribute) and n.attr == "environ" and isinstance(n.value, ast.Name) and n.value.id == "os"


def _names(t):
    """module constants NAME = "X" and loop variables over a tuple of strings (for k in ("A", "B")) -> {name: [strings]}"""
    m = {}
    for n in ast.walk(t):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and \
                isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            m[n.targets[0].id] = [n.value.value]
        gens = n.generators if isinstance(n, (ast.DictComp, ast.ListComp, ast.SetComp, ast.GeneratorExp)) else \
            [n] if isinstance(n, ast.For) else []
        for g in gens:
            if isinstance(g.target, ast.Name) and isinstance(g.iter, (ast.Tuple, ast.List)) and g.iter.elts and \
                    all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in g.iter.elts):
                m[g.target.id] = [e.value for e in g.iter.elts]
    return m


def _str_or_name(a, names):
    if isinstance(a, ast.Constant) and isinstance(a.value, str): return [a.value]
    if isinstance(a, ast.Name) and a.id in names: return names[a.id]
    if isinstance(a, ast.Attribute) and a.attr in names: return names[a.attr]      # MT.D2_ENV
    return None


def reads(root):
    """(name, default or ..., file, line); default ... = none written at the reader or not a plain string"""
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "tests", "__pycache__")]
        for f in fn:
            if not f.endswith(".py"): continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, root)
            try: t = ast.parse(open(p, encoding="utf-8").read())
            except SyntaxError: continue
            names = _names(t)
            for n in ast.walk(t):
                name, dflt = None, ...
                if isinstance(n, ast.Call) and n.args and _str_or_name(n.args[0], names):
                    fn_ = n.func
                    if (isinstance(fn_, ast.Attribute) and fn_.attr == "get" and _is_environ(fn_.value)) or \
                       (isinstance(fn_, ast.Attribute) and fn_.attr == "getenv" and isinstance(fn_.value, ast.Name) and fn_.value.id == "os"):
                        many = _str_or_name(n.args[0], names)
                        for extra in many[1:]: out.append((extra, ..., rel, n.lineno))
                        name = many[0]
                        if len(n.args) > 1:
                            a = n.args[1]
                            if isinstance(a, ast.Constant) and (a.value is None or isinstance(a.value, str)): dflt = a.value
                        else: dflt = None
                elif isinstance(n, ast.Subscript) and _is_environ(n.value) and isinstance(n.ctx, ast.Load):
                    s = n.slice
                    if isinstance(s, ast.Constant) and isinstance(s.value, str): name = s.value
                elif isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)) and \
                        _is_environ(n.comparators[0]) and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str):
                    name = n.left.value
                if name: out.append((name, dflt, rel, n.lineno))
    return out


class SettingsRegistry(unittest.TestCase):
    def test_every_read_is_listed(self):
        R = reads(ROOT); self.assertGreater(len(R), 100)
        missing = sorted({f"{n} ({f}:{l})" for n, d, f, l in R if n not in PS.SETTINGS and n not in PS.SYSTEM})
        self.assertEqual(missing, [], "add these to scripts/percival_settings.py")

    def test_defaults_match(self):
        norm = lambda v: "" if v is None else v
        bad = []
        for n, d, f, l in reads(ROOT):
            if n not in PS.SETTINGS or d is ... or d is None or (n, f) in DIFFERENT: continue
            if norm(d) != norm(PS.SETTINGS[n][0]): bad.append(f"{n} {d!r} at {f}:{l}, listed {PS.SETTINGS[n][0]!r}")
        self.assertEqual(bad, [])

    def test_nothing_listed_that_nobody_reads(self):
        used = {n for n, *_ in reads(ROOT)}
        self.assertEqual(sorted(set(PS.SETTINGS) - used), [])

    def test_get_refuses_unknown_names(self):
        with self.assertRaises(KeyError): PS.get("CSS_NO_SUCH_SETTING")
        self.assertEqual(PS.get("CSS_RANK"), os.environ.get("CSS_RANK", "v4"))

    def test_one_version(self):
        from uengine.setup import CURRENT_APP_VERSION
        self.assertEqual(CURRENT_APP_VERSION, PS.version())
        self.assertTrue(PS.version().startswith("v"), PS.version())


if __name__ == "__main__":
    unittest.main()
