"""Cross-platform file operations: APFS clone on macOS, verified copy on Windows/Linux, Trash, atomic replace."""
import ctypes
import hashlib
import os
import shutil
import subprocess
import sys
import time


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verified_copy_file(src: str, dst: str) -> str:
    """Copy src to dst via a temporary file and verify SHA-256 before atomic replace."""
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    try:
        from uengine.transfer import checked_copy as CC
        if hasattr(CC, "copy_file"):
            CC.copy_file(src, dst)
            return "verified_copy"
    except Exception:
        pass
    expected = sha256_file(src)
    tmp = f"{dst}.tmp.{os.getpid()}"
    try:
        shutil.copy2(src, tmp)
        if sha256_file(tmp) != expected:
            raise IOError(f"SHA-256 verification failed copying {src} -> {dst}")
        atomic_replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return "verified_copy"


def clone_or_copy_file(src: str, dst: str) -> str:
    """Use APFS clonefile/cp -c on macOS when available, else verified copy."""
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["cp", "-c", src, dst], capture_output=True)
            if r.returncode == 0:
                return "apfs_clone"
        except Exception:
            pass
    return verified_copy_file(src, dst)


def clone_tree_macos(src: str, dst: str) -> bool:
    """macOS APFS copy-on-write clone of a directory tree via clonefile(2)."""
    if sys.platform != "darwin":
        return False
    try:
        libc = ctypes.CDLL("libc.dylib", use_errno=True)
        rc = libc.clonefile(os.fsencode(src), os.fsencode(dst), ctypes.c_int(0x0001))
        return rc == 0
    except Exception:
        return False


def clone_or_copy_tree(src: str, dst: str) -> str:
    """Clone directory tree on APFS (macOS) or perform a verified copy on Windows/Linux."""
    if clone_tree_macos(src, dst):
        return "apfs_clone"
    for root, _, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target_dir = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target_dir, exist_ok=True)
        for fn in files:
            verified_copy_file(os.path.join(root, fn), os.path.join(target_dir, fn))
    return "verified_copy"


def atomic_replace(src_tmp: str, dst: str, retries: int = 5, delay_s: float = 0.05) -> None:
    """os.replace with brief retry on Windows PermissionError (indexer/AV transient lock)."""
    attempts = retries if sys.platform.startswith("win") else 1
    for i in range(attempts):
        try:
            os.replace(src_tmp, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay_s * (i + 1))


def move_to_trash(path: str) -> tuple[bool, str]:
    """Move a file or folder to the OS Trash / Recycle Bin without permanent deletion."""
    ap = os.path.abspath(path)
    if not os.path.exists(ap):
        return False, f"not found: {ap}"
    if sys.platform == "darwin":
        escaped = ap.replace("\\", "\\\\").replace('"', '\\"')
        r = subprocess.run(
            ["osascript", "-e", f'tell application "Finder" to delete (POSIX file "{escaped}" as alias)'],
            capture_output=True,
            text=True,
        )
        return r.returncode == 0, (r.stderr or r.stdout or "").strip()
    if sys.platform.startswith("win"):
        escaped = ap.replace("'", "''")
        is_dir = os.path.isdir(ap)
        method = "DeleteDirectory" if is_dir else "DeleteFile"
        ps = (
            "Add-Type -AssemblyName Microsoft.VisualBasic; "
            f"[Microsoft.VisualBasic.FileIO.FileSystem]::{method}("
            f"'{escaped}', 'OnlyErrorDialogs', 'SendToRecycleBin')"
        )
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        return r.returncode == 0, (r.stderr or r.stdout or "").strip()
    for tool in (["gio", "trash", ap], ["trash-put", ap]):
        if shutil.which(tool[0]):
            r = subprocess.run(tool, capture_output=True, text=True)
            return r.returncode == 0, (r.stderr or r.stdout or "").strip()
    return False, "no trash utility available on this platform"
