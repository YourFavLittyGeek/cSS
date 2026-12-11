"""lumos3d - LUMOS-trace (3-D lesion extent completion) and LUMOS-3D (3-D cortical ribbon + native cube MRI model).

Evaluation-only research package; does not modify detect_css.py, meta.py, or the live app.
"""
from .trace import trace_lesion, trace_study_objects

__all__ = ["trace_lesion", "trace_study_objects"]
