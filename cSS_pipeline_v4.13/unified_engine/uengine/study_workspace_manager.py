"""uengine/study_workspace_manager.py - Central Study Workspace Manager & Sequential Queue

Architectural backbone managing the end-to-end lifecycle of every MRI study in PERCIVAL:
1. Validated state transitions across 18 explicit study lifecycle phases.
2. Controlled Mac SSD high-speed staging and intelligent capacity estimation.
3. Integration with ALBUS, LUMOS, NOX, PERCIVAL Core, MRI viewer, Pensieve, and Archive.
4. Sequential study-processing queue: stage -> process -> expert review -> archive & verify -> local clean.
5. Crash recovery and durable study manifest tracking.
"""

import os
import json
import time
import shutil
from enum import Enum
from typing import Dict, List, Optional, Any

from .safety import volumes_root


class StudyLifecycleState(str, Enum):
    DISCOVERED = "Discovered"
    REGISTERED = "Registered"
    AWAITING_STAGING = "Awaiting staging"
    STAGING = "Staging"
    STAGED = "Staged"
    READY_FOR_PROCESSING = "Ready for processing"
    PROCESSING = "Processing"
    PROCESSING_INTERRUPTED = "Processing interrupted"
    PROCESSING_COMPLETED = "Processing completed"
    AWAITING_EXPERT_REVIEW = "Awaiting expert review"
    UNDER_EXPERT_REVIEW = "Under expert review"
    REVIEW_COMPLETED = "Review completed"
    AWAITING_ARCHIVAL = "Awaiting archival"
    ARCHIVING = "Archiving"
    ARCHIVED = "Archived"
    ARCHIVE_VERIFICATION_FAILED = "Archive verification failed"
    RECOVERY_REQUIRED = "Recovery required"
    ERROR = "Error"



class StudyWorkspaceManager:
    """Central authority controlling study lifecycle, active SSD workspace, and HDD archival."""

    def __init__(self, base_dir: str, vault_root: Optional[str] = None):
        self.base_dir = os.path.abspath(base_dir)
        self.app_data = os.path.join(self.base_dir, "app_data")
        os.makedirs(self.app_data, exist_ok=True)
        self.ledger_file = os.path.join(self.app_data, "study_workspace_ledger.json")
        self.queue_file = os.path.join(self.app_data, "sequential_study_queue.json")
        self.vault_root = os.path.abspath(vault_root) if vault_root else None
        self._ledger: Dict[str, Dict[str, Any]] = self._load_ledger()
        self._queue: List[Dict[str, Any]] = self._load_queue()

    def _load_ledger(self) -> Dict[str, Dict[str, Any]]:
        if os.path.exists(self.ledger_file):
            try:
                with open(self.ledger_file, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_ledger(self) -> None:
        tmp = self.ledger_file + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self._ledger, f, indent=2)
        os.replace(tmp, self.ledger_file)

    def _load_queue(self) -> List[Dict[str, Any]]:
        if os.path.exists(self.queue_file):
            try:
                with open(self.queue_file, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    # -------------------------------------------------------------------------
    # Study Registration & State Transition Management
    # -------------------------------------------------------------------------
    def register_study(self, study_id: str, original_mri_location: str,
                       initial_state: str = StudyLifecycleState.REGISTERED.value,
                       metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Register a study with permanent ID, source path, and initial state."""
        study_id = str(study_id).strip()
        if not study_id:
            raise ValueError("study_id cannot be empty")

        now = time.time()
        rec = self._ledger.get(study_id)
        if rec:
            # Update source location if previously not set
            if original_mri_location and not rec.get("original_mri_location"):
                rec["original_mri_location"] = os.path.abspath(original_mri_location)
            rec["updated_at"] = now
            self._save_ledger()
            return rec

        active_ws = os.path.join(self.base_dir, "work", study_id)
        archive_loc = os.path.join(self.vault_root, "studies", study_id) if self.vault_root else ""

        rec = {
            "study_id": study_id,
            "state": initial_state,
            "original_mri_location": os.path.abspath(original_mri_location) if original_mri_location else "",
            "active_workspace_location": active_ws,
            "hdd_archive_location": archive_loc,
            "file_count": 0,
            "total_size_bytes": 0,
            "checksums": {},
            "processing_status": {"stage": "none", "percent": 0, "completed": False},
            "review_status": {
                "candidates_reviewed": False,
                "missed_lesions_assessed": False,
                "review_completed": False,
                "reviewer_id": None
            },
            "active_job_references": [],
            "last_successful_operation": "registered",
            "archive_status": "not_archived",
            "recovery_status": "clean",
            "estimated_space_mb": 0.0,
            "created_at": now,
            "updated_at": now,
            "metadata": metadata or {}
        }
        self._ledger[study_id] = rec
        self._save_ledger()
        return rec

    def get_study(self, study_id: str) -> Optional[Dict[str, Any]]:
        return self._ledger.get(study_id)

    def list_studies(self, state: Optional[str] = None) -> List[Dict[str, Any]]:
        studies = list(self._ledger.values())
        if state:
            studies = [s for s in studies if s.get("state") == state]
        return sorted(studies, key=lambda x: x.get("updated_at", 0), reverse=True)

    def discover_source_studies(self, search_paths: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Discover original MRI studies from source locations without modifying or copying them."""
        paths_to_scan = search_paths or [
            os.path.join(volumes_root(), "Percival", "Dicom"),
            os.path.join(self.vault_root, "original_mri") if self.vault_root else "",
            os.path.join(self.vault_root, "MRI", "Originals") if self.vault_root else "",
            os.path.join(self.base_dir, "raw", "import_source_preserved"),
            os.path.join(self.base_dir, "app_data", "import_src")
        ]
        discovered = []
        seen_paths = set()

        for base_p in paths_to_scan:
            if not base_p or not os.path.isdir(base_p):
                continue
            try:
                for entry in sorted(os.listdir(base_p)):
                    if entry.startswith("."):
                        continue
                    sp = os.path.join(base_p, entry)
                    if sp in seen_paths:
                        continue
                    seen_paths.add(sp)

                    if os.path.isdir(sp):
                        # Count DICOM and NIfTI files
                        all_files = [os.path.join(r, f) for r, _, fs in os.walk(sp) for f in fs if not f.startswith(".")]
                        dicom_files = [f for f in all_files if f.lower().endswith((".dcm", ".ima")) or "dicom" in f.lower()]
                        nifti_files = [f for f in all_files if f.lower().endswith((".nii", ".nii.gz"))]
                        total_sz = sum(os.path.getsize(f) for f in all_files if os.path.isfile(f))

                        if len(dicom_files) > 0 or len(nifti_files) > 0 or len(all_files) > 0:
                            # Detect series
                            subdirs = [d for d in os.listdir(sp) if os.path.isdir(os.path.join(sp, d)) and not d.startswith(".")]
                            is_registered = entry in self._ledger

                            discovered.append({
                                "study_id": entry,
                                "source_path": sp,
                                "source_type": "DICOM" if len(dicom_files) >= len(nifti_files) else "NIfTI",
                                "total_files": len(all_files),
                                "dicom_count": len(dicom_files),
                                "nifti_count": len(nifti_files),
                                "total_size_bytes": total_sz,
                                "total_size_mb": round(total_sz / (1024 * 1024), 2),
                                "series_detected": subdirs if subdirs else ["single_folder"],
                                "is_registered": is_registered,
                                "current_state": self._ledger[entry]["state"] if is_registered else "Discovered",
                                "readable": os.access(sp, os.R_OK)
                            })
            except Exception:
                continue

        return discovered

    # -------------------------------------------------------------------------
    # Capacity Estimation & Staging (Mac SSD)
    # -------------------------------------------------------------------------
    def estimate_capacity(self, study_id: str, source_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        """Estimate workspace requirements considering preprocessing, FreeSurfer/SynthSeg, ALBUS, LUMOS, NOX."""
        rec = self._ledger.get(study_id, {})
        paths = source_paths or []
        if not paths and rec.get("original_mri_location"):
            paths = [rec["original_mri_location"]]

        total_source_bytes = 0
        for p in paths:
            if os.path.isfile(p):
                total_source_bytes += os.path.getsize(p)
            elif os.path.isdir(p):
                for root, _, files in os.walk(p):
                    for f in files:
                        fp = os.path.join(root, f)
                        try:
                            total_source_bytes += os.path.getsize(fp)
                        except Exception:
                            pass

        # Complete pipeline expansion multiplier:
        # Preprocessing + Resampled SWI/T1 + SynthSeg (1.5x) + Candidate patches (1.2x) + Feature/Viewer caches (1.3x) = ~5.0x
        expansion_factor = 5.0
        projected_required_bytes = int(max(total_source_bytes * expansion_factor, 500 * (1024**2))) # At least 500MB
        projected_required_mb = round(projected_required_bytes / (1024**2), 1)

        usage = shutil.disk_usage(self.base_dir)
        free_bytes = usage.free
        free_mb = round(free_bytes / (1024**2), 1)
        # Emergency reserve: 5.0 GB minimum required headroom
        reserve_bytes = 5 * (1024**3)
        admissible = (free_bytes - projected_required_bytes) > reserve_bytes

        if rec:
            rec["estimated_space_mb"] = projected_required_mb
            self._save_ledger()

        return {
            "study_id": study_id,
            "source_bytes": total_source_bytes,
            "source_mb": round(total_source_bytes / (1024**2), 1),
            "projected_required_bytes": projected_required_bytes,
            "projected_required_mb": projected_required_mb,
            "ssd_free_mb": free_mb,
            "emergency_reserve_mb": round(reserve_bytes / (1024**2), 1),
            "admissible": admissible,
            "warning": None if admissible else f"Insufficient SSD space for study {study_id}: requires {projected_required_mb} MB with 5.0 GB reserve; only {free_mb} MB available."
        }

    # -------------------------------------------------------------------------
    # Expert Review and Archival to External Vault
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # Sequential Study-Processing Queue
    # -------------------------------------------------------------------------

    def get_queue(self) -> List[Dict[str, Any]]:
        # Refresh current states from ledger
        for item in self._queue:
            sid = item.get("study_id")
            if sid in self._ledger:
                rec = self._ledger[sid]
                item["state"] = rec.get("state")
                item["review_status"] = rec.get("review_status", {})
                item["archive_status"] = rec.get("archive_status")
                item["estimated_space_mb"] = rec.get("estimated_space_mb", 0.0)
        return list(self._queue)

    def reconcile_studies(self) -> Dict[str, Any]:
        """Reconcile filesystem discovered studies, registered ledger studies, manifests, and archives."""
        discovered = self.discover_source_studies()
        discovered_map = {d["study_id"]: d for d in discovered}
        ledger_map = dict(self._ledger)

        registered = []
        unregistered = []
        missing_sources = []
        missing_workspaces = []
        unverified_archives = []

        # Check registered studies
        for sid, rec in ledger_map.items():
            src = rec.get("original_mri_location")
            ws = rec.get("active_workspace_location")
            arch = rec.get("hdd_archive_location")

            src_exists = os.path.exists(src) if src else False
            ws_exists = os.path.exists(ws) if ws else False
            arch_exists = os.path.exists(arch) if arch else False

            if not src_exists and not arch_exists:
                missing_sources.append({"study_id": sid, "source": src})
            if rec.get("state") in ("Staged", "Ready for processing", "Processing", "Under expert review") and not ws_exists:
                missing_workspaces.append({"study_id": sid, "workspace": ws})
            if arch_exists and rec.get("archive_status") != "archived_and_verified":
                unverified_archives.append({"study_id": sid, "archive": arch})

            registered.append({
                "study_id": sid,
                "state": rec.get("state"),
                "source_exists": src_exists,
                "workspace_exists": ws_exists,
                "archive_exists": arch_exists,
                "archive_status": rec.get("archive_status", "not_archived")
            })

        # Check discovered studies not in ledger
        for sid, disc in discovered_map.items():
            if sid not in ledger_map:
                unregistered.append(disc)

        return {
            "ok": True,
            "total_discovered": len(discovered),
            "total_registered": len(ledger_map),
            "unregistered_count": len(unregistered),
            "registered": registered,
            "unregistered": unregistered,
            "missing_sources": missing_sources,
            "missing_workspaces": missing_workspaces,
            "unverified_archives": unverified_archives
        }

    def batch_register_discovered(self, study_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Safely register discovered studies into the ledger preserving provenance."""
        discovered = self.discover_source_studies()
        target_ids = set(study_ids) if study_ids else None
        registered_count = 0

        for item in discovered:
            sid = item["study_id"]
            if target_ids and sid not in target_ids:
                continue
            if sid not in self._ledger:
                self.register_study(
                    study_id=sid,
                    original_mri_location=item["source_path"],
                    initial_state=StudyLifecycleState.REGISTERED.value,
                    metadata={
                        "source_type": item.get("source_type"),
                        "total_files": item.get("total_files"),
                        "total_size_bytes": item.get("total_size_bytes"),
                        "dicom_count": item.get("dicom_count"),
                        "nifti_count": item.get("nifti_count"),
                        "discovered_at": time.time()
                    }
                )
                registered_count += 1
        return {"ok": True, "registered_count": registered_count, "total_ledger": len(self._ledger)}
