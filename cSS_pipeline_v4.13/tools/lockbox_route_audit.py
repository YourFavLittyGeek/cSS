"""lockbox_route_audit.py - P2.2c item 1 (2026-12-08): every HTTP route of the app (app/css_app.py) and the reviewer (scripts/review_web.py),
read from the SOURCE (Python ast), with the request fields each route reads. Read-only; no server is started, no project is opened.

For each route: server, method, path (exact, or a prefix + operation for the sub-dispatchers such as /api/percival/<op>), and how a study
can be named in it:
  keys        the query / body keys the route's code reads (q["k"], q.get("k"), d["k"], d.get("k"))
  whole       the route hands the whole request to another function (any key may name a study)
  path        the study is part of the path (sub-dispatchers whose operation is followed by a study segment, file routes)
The lockbox gate does not depend on this list: lockbox.request_names_lockbox scans every value, key, list item and path segment of every
request before any route runs. The list is the audit (what exists) and drives tests/test_p22c.py (one request per route against a sealed exam).

usage: python tools/lockbox_route_audit.py [--json] [--md]
"""
import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "css_app.py")
REVIEW = os.path.join(ROOT, "scripts", "review_web.py")


def _const(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def _consts(n):
    if _const(n) is not None: return [_const(n)]
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)): return [c for c in (_const(e) for e in n.elts) if c is not None]
    return []


def keys_read(node, names):
    """string keys read from the dicts called <names> anywhere under node; whole=True when such a dict is passed on as an argument"""
    ks, whole = set(), False
    for n in ast.walk(node):
        if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id in names:
            k = _const(n.slice)
            if k is not None: ks.add(k)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and isinstance(n.func.value, ast.Name) \
                and n.func.value.id in names and n.args:
            k = _const(n.args[0])
            if k is not None: ks.add(k)
        elif isinstance(n, ast.Call):
            for a in list(n.args) + [k.value for k in n.keywords]:
                if isinstance(a, ast.Name) and a.id in names and not (isinstance(n.func, ast.Name) and n.func.id in ("dict", "len", "bool", "str")):
                    whole = True
    return ks, whole


def _path_tests(test):
    """('eq', '/x') / ('in', ['/a', '/b']) / ('prefix', '/api/x/') / ('re', pattern) for the u.path tests in an if-condition"""
    out = []
    for n in ast.walk(test):
        if isinstance(n, ast.Compare) and isinstance(n.left, ast.Attribute) and n.left.attr == "path" and len(n.ops) == 1:
            if isinstance(n.ops[0], ast.Eq): out += [("eq", c) for c in _consts(n.comparators[0])]
            elif isinstance(n.ops[0], ast.In): out += [("eq", c) for c in _consts(n.comparators[0])]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "startswith" \
                and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "path" and n.args:
            out += [("prefix", c) for c in _consts(n.args[0])]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "fullmatch" and n.args and _const(n.args[0]):
            if any(isinstance(a, ast.Attribute) and a.attr == "path" for a in n.args[1:]): out.append(("re", _const(n.args[0])))
    return out


def _dispatch_target(body):
    """the sub-dispatcher a prefix route calls: name of F in F(u.path[n:], ...)"""
    for n in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args and isinstance(n.args[0], ast.Subscript) \
                and isinstance(n.args[0].value, ast.Attribute) and n.args[0].value.attr == "path":
            return n.func.id
    return None


def _ops(fn):
    """{op: if-node} for op == "x" / op in (...) tests in a dispatcher (first argument = the operation)"""
    if not fn.args.args: return {}, None
    opn = fn.args.args[0].arg; par = fn.args.args[1].arg if len(fn.args.args) > 1 else None
    found = {}
    for n in ast.walk(fn):
        if isinstance(n, ast.If):
            for c in ast.walk(n.test):
                if isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id == opn and len(c.ops) == 1 \
                        and isinstance(c.ops[0], (ast.Eq, ast.In)):
                    for o in _consts(c.comparators[0]): found.setdefault(o, n)
    return found, par


def _handler_routes(tree, cls, meths, server, funcs, req_names):
    out = []
    for c in ast.walk(tree):
        if not (isinstance(c, ast.ClassDef) and c.name == cls): continue
        for m in c.body:
            if not (isinstance(m, ast.FunctionDef) and m.name in meths): continue
            method = "GET" if "GET" in m.name else "POST"
            for n in ast.walk(m):
                if not isinstance(n, ast.If): continue
                for kind, p in _path_tests(n.test):
                    tgt = _dispatch_target(n.body) if kind == "prefix" else None
                    if tgt and tgt in funcs:
                        ops, par = _ops(funcs[tgt])
                        for o, node in sorted(ops.items()):
                            ks, whole = keys_read(node, {par} if par else set())
                            out.append(dict(server=server, method=method, path=p + o, dispatcher=tgt, keys=sorted(ks), whole=whole))
                        fks, fwhole = keys_read(funcs[tgt], {par} if par else set())
                        out.append(dict(server=server, method=method, path=p + "<other>", dispatcher=tgt, keys=sorted(fks), whole=fwhole))
                    else:
                        ks, whole = keys_read(ast.Module(body=n.body, type_ignores=[]), req_names)
                        out.append(dict(server=server, method=method, path=p if kind != "re" else f"re:{p}", dispatcher="", keys=sorted(ks), whole=whole))
    seen, uniq = set(), []
    for r in out:
        k = (r["server"], r["method"], r["path"])
        if k not in seen: seen.add(k); uniq.append(r)
    return uniq


def app_routes():
    t = ast.parse(open(APP).read())
    funcs = {f.name: f for f in t.body if isinstance(f, ast.FunctionDef)}
    return _handler_routes(t, "H", ("_do_GET", "_do_POST"), "app", funcs, {"q", "d", "q_"})


def review_routes():
    src = open(REVIEW).read(); t = ast.parse(src)
    found = _handler_routes(t, "H", ("do_GET", "do_POST"), "reviewer", {}, {"q", "d"})
    ns = {}
    for n in t.body:                                                    # the ROUTES / OS_ROUTES tables are the reviewer's own route list
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id in ("ROUTES", "OS_ROUTES") for x in n.targets):
            ns[n.targets[0].id] = ast.literal_eval(n.value)
    table = set(ns.get("ROUTES", {})) | set(ns.get("OS_ROUTES", set()))
    by = {(r["method"], r["path"]): r for r in found}
    out = []
    for m, p in sorted(table):
        r = by.get((m, p)) or dict(server="reviewer", method=m, path=p, dispatcher="", keys=[], whole=False)
        r = dict(r, in_table=True); out.append(r)
    for r in found:
        if (r["method"], r["path"]) not in table: out.append(dict(r, in_table=False))
    return out


def naming(r):
    k = [x for x in r["keys"]]
    s = ", ".join(k) if k else "-"
    if r.get("whole"): s += " (+ the whole request is passed on)"
    return s


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    R = app_routes() + review_routes()
    if "--json" in a: print(json.dumps(R, indent=1)); return 0
    print(f"{len(R)} routes: app {sum(r['server'] == 'app' for r in R)}, reviewer {sum(r['server'] == 'reviewer' for r in R)}")
    if "--md" in a:
        print("| server | method | route | request fields read |"); print("|---|---|---|---|")
        for r in R: print(f"| {r['server']} | {r['method']} | `{r['path']}` | {naming(r)} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
