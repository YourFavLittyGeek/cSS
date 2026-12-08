"""Cross-platform user notification and admin-privilege helpers."""
import subprocess
import sys


def send_notification(title: str, message: str, logger=None) -> bool:
    """Show a desktop notification on macOS (osascript) and log on all platforms."""
    if logger is not None:
        try:
            logger(f"[{title}] {message}")
        except Exception:
            pass
    if sys.platform == "darwin":
        t = str(title).replace('"', '\\"')
        m = str(message).replace('"', '\\"')
        r = subprocess.run(
            ["osascript", "-e", f'display notification "{m}" with title "{t}"'],
            capture_output=True,
        )
        return r.returncode == 0
    return True


def request_admin_chmod_read(path: str) -> tuple[bool, str]:
    """On macOS, prompt via Finder/osascript to make a file readable; unsupported on Windows."""
    if sys.platform != "darwin":
        return False, "administrator chmod prompt is macOS-only"
    p = str(path).replace('"', '\\"')
    script = f'do shell script "chmod a+r " & quoted form of "{p}" with administrator privileges'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return r.returncode == 0, (r.stderr or r.stdout or "").strip()
