#!/usr/bin/env python3
"""lumos3d_run_all.py - Single-command runner for LUMOS-trace (Part A) and LUMOS-3D (Part B) on clones."""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def free_inactive_gb():
    """Return (free + inactive) memory in GB on macOS using vm_stat."""
    try:
        out = subprocess.check_output(["vm_stat"], text=True)
        pages = {}
        for line in out.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                v = v.strip().rstrip(".")
                if v.isdigit():
                    pages[k.strip()] = int(v)
        free_p = pages.get("Pages free", 0) + pages.get("Pages inactive", 0)
        return free_p * 16384 / (1024 ** 3)
    except Exception:
        return 16.0


def _run(py, script, args, nice=15, threads=2):
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["MKL_NUM_THREADS"] = str(threads)
    env["VECLIB_MAXIMUM_THREADS"] = str(threads)
    cmd = ["nice", "-n", str(nice), py, os.path.join(HERE, script)] + args
    print("RUN:", " ".join(cmd), flush=True)
    rc = subprocess.call(cmd, env=env)
    if rc != 0:
        sys.exit(rc)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--skip-cube", action="store_true")
    a = ap.parse_args(argv)

    mem_gb = free_inactive_gb()
    print(f"Free+inactive memory: {mem_gb:.1f} GB", flush=True)
    if mem_gb < 8.0:
        sys.exit(f"Refusing heavy run: free+inactive memory {mem_gb:.1f} GB < 8.0 GB")

    _run(a.python, "lumos3d_a1_a2.py", ["a1", "--base", a.base, "--work", a.work, "--out", a.out], threads=a.threads)
    _run(a.python, "lumos3d_a1_a2.py", ["a2", "--base", a.base, "--work", a.work, "--out", a.out], threads=a.threads)
    _run(a.python, "lumos3d_a3_a4.py", ["a3", "--base", a.base, "--work", a.work, "--out", a.out, "--seeds", str(a.seeds)], threads=a.threads)
    _run(a.python, "lumos3d_a3_a4.py", ["a4", "--base", a.base, "--work", a.work, "--out", a.out], threads=a.threads)
    _run(a.python, "lumos3d_b.py", ["cache", "--base", a.base, "--work", a.work, "--out", a.out], threads=a.threads)

    eval_args = ["eval", "--base", a.base, "--work", a.work, "--out", a.out,
                 "--seeds", str(a.seeds), "--epochs", str(a.epochs), "--threads", str(a.threads)]
    if a.skip_cube or free_inactive_gb() < 10.0:
        eval_args.append("--skip-cube")
    _run(a.python, "lumos3d_b.py", eval_args, threads=a.threads)
    _run(a.python, "lumos3d_b.py", eval_args + ["--exclude", "Study-027"], threads=a.threads)
    return 0


if __name__ == "__main__":
    sys.exit(main())
