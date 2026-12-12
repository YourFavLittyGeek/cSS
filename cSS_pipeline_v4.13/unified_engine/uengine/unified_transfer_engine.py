"""uengine/unified_transfer_engine.py - shared file helpers for the storage code.

The older UnifiedTransferEngine class (staging, archive and queue copies) was removed on 2026-12-12 at the
user's request: every copy now goes through the uengine/transfer package (TransferService) or
app/pensieve_move.py. What stays here are the two helpers the rest of the code still uses:
compute_sha256 (one streaming SHA-256 for every storage module) and flush_durability (used by transfer/copier.py).
"""

import os
import sys
import hashlib
from typing import Tuple

try:
    import fcntl
    HAS_F_FULLFSYNC = hasattr(fcntl, "F_FULLFSYNC")
except ImportError:
    fcntl = None
    HAS_F_FULLFSYNC = False


DEFAULT_CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB streaming buffer


def compute_sha256(path: str, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    """Compute SHA-256 hash of a file using bounded memory streaming."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def flush_durability(fd: int) -> Tuple[bool, str]:
    """Flush file descriptor to disk ensuring full physical sync when supported."""
    if sys.platform == "darwin" and HAS_F_FULLFSYNC and fcntl:
        try:
            fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
            return True, "F_FULLFSYNC"
        except Exception:
            pass
    try:
        os.fsync(fd)
        return True, "os.fsync"
    except Exception as e:
        return False, f"flush_failed: {e}"
