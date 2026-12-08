"""Service lifecycle and job-resume helpers (Windows service via sc/NSSM, foreground on macOS)."""
import subprocess
import sys


def service_status(name: str = "PercivalServer") -> dict:
    """Query Windows service state when on Windows; report foreground mode otherwise."""
    if not sys.platform.startswith("win"):
        return {"installed": False, "state": "foreground", "platform": sys.platform}
    try:
        r = subprocess.run(["sc.exe", "query", name], capture_output=True, text=True, timeout=10)
        out = r.stdout or ""
        if r.returncode != 0:
            return {"installed": False, "state": "not_installed", "platform": sys.platform}
        state = "unknown"
        for line in out.splitlines():
            if "STATE" in line:
                if "RUNNING" in line:
                    state = "running"
                elif "STOPPED" in line:
                    state = "stopped"
                break
        return {"installed": True, "state": state, "platform": sys.platform}
    except Exception as exc:
        return {"installed": False, "state": f"error: {exc}", "platform": sys.platform}


def resume_interrupted_jobs(patients: list[dict]) -> int:
    """Reset interrupted running/paused jobs back to waiting on startup."""
    resumed = 0
    for p in patients:
        if p.get("status") in ("running", "paused"):
            p.update(status="waiting", step="", note="restarted after the app was closed")
            resumed += 1
        p.pop("pm_run", None)
    return resumed
