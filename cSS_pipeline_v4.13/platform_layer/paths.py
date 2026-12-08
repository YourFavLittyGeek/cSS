"""Cross-platform path resolution, UNC/long-path handling, and WSL2 path translation."""
import os
import sys


def is_windows_path(p: str) -> bool:
    s = str(p)
    return (len(s) >= 2 and s[1] == ":" and s[0].isalpha()) or s.startswith("\\\\")


def long_path(p: str) -> str:
    """Return a Windows \\\\?\\ long-path when needed (>240 chars or UNC); unchanged on POSIX."""
    s = str(p)
    if not sys.platform.startswith("win"):
        return s
    if s.startswith("\\\\?\\"):
        return s
    ap = os.path.abspath(s)
    if len(ap) < 240:
        return ap
    if ap.startswith("\\\\"):
        return "\\\\?\\UNC\\" + ap.lstrip("\\")
    return "\\\\?\\" + ap


def to_wsl_path(p: str) -> str:
    """Convert a Windows drive path (C:\\foo\\bar) to /mnt/c/foo/bar; POSIX paths pass through."""
    raw = str(p).replace("\\", "/")
    if len(raw) >= 2 and raw[1] == ":" and raw[0].isalpha():
        drive = raw[0].lower()
        rest = raw[2:].lstrip("/")
        return f"/mnt/{drive}/{rest}" if rest else f"/mnt/{drive}"
    return raw


def from_wsl_path(p: str) -> str:
    """Convert /mnt/c/foo/bar to C:\\foo\\bar when running on Windows; unchanged otherwise."""
    s = str(p)
    if not sys.platform.startswith("win"):
        return s
    if s.startswith("/mnt/") and len(s) >= 6 and s[5] in ("/", ""):
        drive = s[5 - 1].upper()
        rest = s[6:].lstrip("/").replace("/", "\\")
        return f"{drive}:\\{rest}" if rest else f"{drive}:\\"
    if s.startswith("/mnt/") and len(s) == 6:
        return f"{s[5].upper()}:\\"
    return s


def app_support_dir(app_name: str = "Percival Dev") -> str:
    """Per-user application support directory across macOS, Windows, and Linux."""
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Application Support/{app_name}")
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
        return os.path.join(base, app_name)
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, app_name)


def project_path_file(app_name: str = "Percival Dev") -> str:
    return os.path.join(app_support_dir(app_name), "project_path")


def resolve_project_base(default_name: str = "Percival_project", fallback_name: str = "css_project") -> str:
    """Resolve $CSS_BASE using env var, saved project_path file, or default home folder."""
    if "CSS_BASE" in os.environ and os.environ["CSS_BASE"]:
        return os.path.abspath(os.path.expanduser(os.environ["CSS_BASE"]))
    cfg_p = project_path_file()
    if os.path.isfile(cfg_p):
        try:
            with open(cfg_p, "r", encoding="utf-8") as f:
                cand = f.read().strip()
                if cand and os.path.isdir(os.path.expanduser(cand)):
                    return os.path.abspath(os.path.expanduser(cand))
        except Exception:
            pass
    percival_proj = os.path.expanduser(f"~/{default_name}")
    if os.path.isdir(percival_proj):
        return os.path.abspath(percival_proj)
    return os.path.abspath(os.path.expanduser(f"~/{fallback_name}"))


def volumes_root() -> str:
    """Root folder where external drives appear (honours PERCIVAL_VOLUMES_ROOT in tests)."""
    env = os.environ.get("PERCIVAL_VOLUMES_ROOT")
    if env:
        return env
    if sys.platform == "darwin":
        return "/Volumes"
    if sys.platform.startswith("win"):
        return ""
    return "/mnt"
