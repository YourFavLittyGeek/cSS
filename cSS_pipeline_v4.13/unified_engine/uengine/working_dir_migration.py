"""working_dir_migration.py - plan a working-directory move for PERCIVAL (capacity, permissions, active jobs).

Executing a migration is disabled (Phase 1e.2 guard in app/css_app.py); the old execute/journal code was removed
on 2026-12-12 at the user's request. Only the read-only plan remains.
"""

import json
import os
import shutil
from typing import Any, Dict, List


class WorkingDirMigrationEngine:
    MANAGED_SUBDIRS = [
        "app_data",
        "data",
        "review",
        "results",
        "subjects",
        "scripts",
        "unified_engine",
        "unified_score",
        "historical",
    ]

    def __init__(self, current_base_dir: str):
        self.current_base_dir = os.path.abspath(current_base_dir)
        self.app_data_dir = os.path.join(self.current_base_dir, "app_data")
        os.makedirs(self.app_data_dir, exist_ok=True)

    def check_active_jobs(self) -> List[Dict[str, Any]]:
        """Inspect if any pipeline jobs are actively running."""
        pat_file = os.path.join(self.app_data_dir, "patients.json")
        active = []
        if os.path.exists(pat_file):
            try:
                with open(pat_file, "r") as f:
                    patients = json.load(f)
                for p in patients:
                    if p.get("status") in ("running", "starting", "paused"):
                        active.append({
                            "code": p.get("code"),
                            "status": p.get("status"),
                            "step": p.get("step")
                        })
            except Exception:
                pass
        return active

    def plan_migration(self, target_dir: str) -> Dict[str, Any]:
        """Analyze source working files and target directory readiness."""
        target_dir = os.path.abspath(os.path.expanduser(target_dir))
        
        # 1. Basic validation
        if target_dir == self.current_base_dir:
            return {"ok": False, "error": "Target directory is identical to current working directory"}

        # 2. Check active jobs
        active_jobs = self.check_active_jobs()
        if active_jobs:
            return {
                "ok": False,
                "error": "Pipeline jobs are currently running. Wait or stop them before migrating.",
                "active_jobs": active_jobs
            }

        # 3. Discover managed files
        files_to_migrate: List[Dict[str, Any]] = []
        total_bytes = 0

        for subdir in self.MANAGED_SUBDIRS:
            s_path = os.path.join(self.current_base_dir, subdir)
            if not os.path.exists(s_path):
                continue
            for root, dirs, files in os.walk(s_path):
                # Skip caches
                dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", ".DS_Store")]
                for file in files:
                    if file == ".DS_Store":
                        continue
                    full_p = os.path.join(root, file)
                    try:
                        sz = os.path.getsize(full_p)
                        rel_p = os.path.relpath(full_p, self.current_base_dir)
                        files_to_migrate.append({
                            "rel_path": rel_p,
                            "source_path": full_p,
                            "size": sz
                        })
                        total_bytes += sz
                    except (PermissionError, OSError):
                        continue

        # 4. Check target capacity and permissions
        os.makedirs(target_dir, exist_ok=True)
        if not os.access(target_dir, os.W_OK):
            return {"ok": False, "error": f"Target directory is not writable: {target_dir}"}

        usage = shutil.disk_usage(target_dir)
        free_bytes = usage.free
        required_bytes = total_bytes + (2 * 1024**3) # 2 GB safety margin

        if free_bytes < required_bytes:
            return {
                "ok": False,
                "error": f"Insufficient space in target. Needed {required_bytes / (1024**3):.1f} GB, available {free_bytes / (1024**3):.1f} GB",
                "required_gb": round(required_bytes / (1024**3), 2),
                "free_gb": round(free_bytes / (1024**3), 2)
            }

        return {
            "ok": True,
            "current_base_dir": self.current_base_dir,
            "target_dir": target_dir,
            "file_count": len(files_to_migrate),
            "total_bytes": total_bytes,
            "total_gb": round(total_bytes / (1024**3), 2),
            "target_free_gb": round(free_bytes / (1024**3), 2),
            "files": files_to_migrate
        }

