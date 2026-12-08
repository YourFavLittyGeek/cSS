"""Cross-platform launcher for FreeSurfer, SynthSeg, SynthStrip, and dcm2niix.

macOS / Linux: runs native binaries directly.
Windows: routes FreeSurfer/SynthSeg/dcm2niix through `wsl.exe` on CPU only.
"""
import os
import shlex
import shutil
import subprocess
import sys

from . import paths


def freesurfer_search_roots() -> list[str]:
    if sys.platform == "darwin":
        return ["/Applications/freesurfer", "/usr/local/freesurfer", "/opt/freesurfer", "~/freesurfer"]
    return ["/usr/local/freesurfer", "/opt/freesurfer", "~/freesurfer"]


def _is_fs_dir(d: str) -> bool:
    return os.path.isfile(os.path.join(d, "SetUpFreeSurfer.sh")) or os.path.isdir(os.path.join(d, "bin"))


def find_freesurfer(search_roots: list[str] | None = None, distro: str = "") -> str:
    """Locate FREESURFER_HOME natively on macOS/Linux, or inside WSL2 on Windows."""
    env_fs = os.environ.get("FREESURFER_HOME", "")
    if env_fs and (sys.platform.startswith("win") or _is_fs_dir(env_fs)):
        return env_fs

    if sys.platform.startswith("win") and not os.environ.get("PERCIVAL_FS_SEARCH"):
        roots = search_roots or freesurfer_search_roots()
        probe = " ".join(shlex.quote(r) for r in roots)
        script = (
            f"for r in {probe}; do "
            "  r_exp=$(eval echo \"$r\"); "
            "  if [ -f \"$r_exp/SetUpFreeSurfer.sh\" ]; then echo \"$r_exp\"; exit 0; fi; "
            "  for sub in \"$r_exp\"/*; do "
            "    if [ -f \"$sub/SetUpFreeSurfer.sh\" ]; then echo \"$sub\"; exit 0; fi; "
            "  done; "
            "done"
        )
        cmd = ["wsl.exe"] + (["-d", distro] if distro else []) + ["--", "bash", "-lc", script]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().splitlines()[0]
        except Exception:
            pass
        return ""

    roots = search_roots or [
        os.path.expanduser(p)
        for p in (os.environ.get("PERCIVAL_FS_SEARCH", "").split(os.pathsep) if os.environ.get("PERCIVAL_FS_SEARCH") else freesurfer_search_roots())
        if p
    ]
    for root in roots:
        if _is_fs_dir(root):
            return root
        if os.path.isdir(root):
            for name in sorted(os.listdir(root), reverse=True):
                sub = os.path.join(root, name)
                if os.path.isdir(sub) and _is_fs_dir(sub):
                    return sub
    return ""


def find_dcm2niix() -> str:
    """Locate dcm2niix on PATH or standard install locations."""
    found = shutil.which("dcm2niix")
    if found:
        return found
    if sys.platform == "darwin" and os.path.isfile("/opt/homebrew/bin/dcm2niix"):
        return "/opt/homebrew/bin/dcm2niix"
    return ""


def translate_arg_for_wsl(arg: str) -> str:
    """Translate Windows drive paths inside tool arguments to /mnt/<drive>/... for WSL2."""
    if paths.is_windows_path(arg):
        return paths.to_wsl_path(arg)
    return arg


def build_tool_command(
    tool: str,
    args: list[str],
    freesurfer_home: str = "",
    distro: str = "",
) -> list[str]:
    """Build the argv list to run a neuroimaging tool on the current platform."""
    if not sys.platform.startswith("win"):
        return [tool, *args]
    wsl_args = " ".join(shlex.quote(translate_arg_for_wsl(a)) for a in args)
    fs = freesurfer_home or os.environ.get("FREESURFER_HOME", "")
    setup = (
        f"export FREESURFER_HOME={shlex.quote(fs)}; "
        f"export CUDA_VISIBLE_DEVICES=''; "
        f"if [ -f \"$FREESURFER_HOME/SetUpFreeSurfer.sh\" ]; then "
        f"source \"$FREESURFER_HOME/SetUpFreeSurfer.sh\" >/dev/null 2>&1; fi; "
        if fs
        else "export CUDA_VISIBLE_DEVICES=''; "
    )
    cmd = ["wsl.exe"]
    if distro:
        cmd.extend(["-d", distro])
    cmd.extend(["--", "bash", "-lc", f"{setup}{shlex.quote(tool)} {wsl_args}".strip()])
    return cmd


def run_tool(
    tool: str,
    args: list[str],
    freesurfer_home: str = "",
    distro: str = "",
    env: dict | None = None,
    timeout: int | None = None,
) -> subprocess.CompletedProcess:
    """Execute a neuroimaging tool natively (macOS/Linux) or via WSL2 (Windows)."""
    cmd = build_tool_command(tool, args, freesurfer_home=freesurfer_home, distro=distro)
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    return subprocess.run(cmd, capture_output=True, text=True, env=run_env, timeout=timeout)
