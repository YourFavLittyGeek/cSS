"""Cross-platform storage, free-space, and share/volume health helpers."""
import os
import plistlib
import shutil
import subprocess
import sys

from . import paths


def free_space_bytes(path: str) -> int | None:
    """Return free bytes on the filesystem containing path (or nearest existing parent)."""
    cur = os.path.abspath(path)
    while cur and not os.path.exists(cur):
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    if not cur or not os.path.exists(cur):
        return None
    try:
        return shutil.disk_usage(paths.long_path(cur)).free
    except OSError:
        return None


def share_health(path: str) -> dict:
    """Check whether a share or vault folder exists, is readable/writable, and has free space."""
    if not path:
        return {"ok": False, "exists": False, "writable": False, "free_bytes": None, "error": "empty path"}
    exists = os.path.isdir(path)
    writable = bool(exists and os.access(path, os.W_OK))
    free_b = free_space_bytes(path)
    return {
        "ok": bool(exists and writable),
        "exists": exists,
        "writable": writable,
        "free_bytes": free_b,
        "error": "" if (exists and writable) else ("missing" if not exists else "not writable"),
    }


def volume_name(vault_path: str, volumes_root: str | None = None) -> str:
    """Return the external volume name for /Volumes/<name>/... on macOS, else ''."""
    if not vault_path:
        return ""
    root = os.path.abspath(volumes_root or paths.volumes_root() or "/Volumes")
    ap = os.path.abspath(vault_path)
    for base in {root.rstrip(os.sep), "/Volumes"}:
        pref = base + os.sep
        if ap.startswith(pref):
            rest = ap[len(pref):]
            return rest.split(os.sep, 1)[0]
    return ""


def _diskutil_blocked_in_tests(runner) -> bool:
    return runner is None and os.environ.get("PERCIVAL_ISOLATED_TEST") == "1"


def find_unmounted_external(vault_path: str, runner=None, volumes_root: str | None = None):
    """On macOS, return the unmounted external diskutil device identifier if present; None elsewhere."""
    if sys.platform != "darwin":
        return None
    name = volume_name(vault_path, volumes_root=volumes_root)
    if not name:
        return None
    if _diskutil_blocked_in_tests(runner):
        raise RuntimeError("diskutil is never run under test isolation")
    run = runner or (lambda cmd: subprocess.run(cmd, capture_output=True))
    try:
        r = run(["diskutil", "list", "-plist", "external"])
        if r.returncode != 0 or not r.stdout:
            return None
        pl = plistlib.loads(r.stdout if isinstance(r.stdout, (bytes, bytearray)) else r.stdout.encode())
        for disk in pl.get("AllDisksAndPartitions") or []:
            for part in [disk] + list(disk.get("Partitions") or []):
                if part.get("VolumeName") == name and not part.get("MountPoint"):
                    return part.get("DeviceIdentifier")
    except Exception:
        return None
    return None


def mount_device(dev: str, runner=None) -> tuple[bool, str]:
    """Mount an unmounted external device on macOS via diskutil; no-op on Windows/Linux."""
    if sys.platform != "darwin":
        return False, "diskutil mount is macOS-only"
    if _diskutil_blocked_in_tests(runner):
        raise RuntimeError("diskutil is never run under test isolation")
    run = runner or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True))
    r = run(["diskutil", "mount", dev])
    out = (r.stdout or r.stderr or "").strip()
    return r.returncode == 0, out or ("mounted" if r.returncode == 0 else "diskutil mount failed")
