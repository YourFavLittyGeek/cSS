"""Cross-platform abstraction layer for Percival (Mac and Windows Server editions).

Callers must not branch on OS directly; all platform-specific behaviour lives here.
Mac behaviour is preserved byte-for-byte; Windows uses WSL2 for FreeSurfer/SynthSeg,
verified copies instead of APFS clones, and native Windows paths/services.
"""
import sys

from . import fs_ops, notify, paths, service, storage, tools_runner

__all__ = [
    "fs_ops",
    "notify",
    "paths",
    "service",
    "storage",
    "tools_runner",
    "is_windows",
    "is_macos",
    "is_linux",
]


def is_windows() -> bool:
    return sys.platform.startswith("win")


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_linux() -> bool:
    return sys.platform.startswith("linux")
