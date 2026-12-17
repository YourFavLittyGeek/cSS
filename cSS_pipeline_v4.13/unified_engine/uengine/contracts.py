"""uengine/contracts.py - Standard Component Contracts for the Percival Architecture

Pipeline:
  MRI -> ALBUS -> LUMOS + NOX -> PERCIVAL CORE -> PERCIVAL SCORE

Supporting Ecosystem:
  - PENSIEVE: Persistent Shared Core Memory & Learning History
  - SHADOW ML: Autonomous Experimental Research Laboratory
  - PERCIVAL GOVERNANCE: Proposal Evaluation, Verification & Promotion
  - PERCIVAL DATA VAULT: External Authoritative Scientific Storage
"""
from dataclasses import dataclass, field
from typing import Dict, Any
import time

@dataclass
class GovernanceProposal:
    """A proposed improvement submitted to PERCIVAL GOVERNANCE."""
    proposal_id: str
    experiment_id: str
    target_component: str
    hypothesis: str
    rationale: str
    validation_results: Dict[str, Any]
    leakage_audit_passed: bool
    sensitivity_loss: float                  # must be <= 0.0 for approval
    false_positive_reduction: float
    verdict: str = "pending"                 # 'pending', 'approved', 'rejected', 'inconclusive'
    approval_reason: str = ""
    promoted_version: str = ""
    timestamp: float = field(default_factory=time.time)
