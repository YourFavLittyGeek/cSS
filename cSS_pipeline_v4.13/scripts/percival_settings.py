"""Every environment setting Percival reads, in one place, with its default.

Read a setting with get("NAME") or flag("NAME"). A name that is not listed here is
refused (KeyError), so a typo cannot silently fall back to a default.

Some modules still read os.environ directly: scripts/detect_css.py (locked),
scripts/css_common.py and the other files pinned in uengine/provenance.py (their hashes
are recorded), and unified_engine modules that run without scripts/ on their path.
tests/test_settings_registry.py checks that every name any of them reads is listed
here, with the same default, so this file stays the complete list.

Defaults are the values the code used before this file existed; nothing changed.
A default of None means "not set" (the reader checks whether it is set at all).
"""
import os

# name: (default, area, what it does)
SETTINGS = {
    # --- where the data lives -------------------------------------------------------
    "CSS_BASE": ("~/css_project", "paths",
        "Project data folder. Scripts fall back to ~/css_project. The app resolves it as CSS_BASE, then "
        "its saved project path, then ~/Percival_project, then ~/css_project, and passes it to every step it starts. "
        "A few audit tools (free_read_web, audit_provenance, lockbox_evaluate, reference_audit tools) default to "
        "~/Percival_project; figures.py and the lockbox default to no folder."),
    "CSS_SUBJECTS_DIR": (None, "paths", "FreeSurfer subjects folder; unset = <project>/subjects."),
    "CSS_TRASH_DIR": (None, "paths", "Where deleted studies go; unset = the project's own trash folder."),
    "CSS_GRADES": (None, "paths", "Radiologist grades CSV for v53_compare; unset = <project>/review/radiologist_grades.csv."),
    "CSS_PROTECTED_PATHS": ("", "paths", "Extra folders the write guard refuses to touch, separated by ':'."),
    "FREESURFER_HOME": (None, "paths", "FreeSurfer install folder; unset = look in the usual places."),
    "FS_LICENSE": ("", "paths", "FreeSurfer licence file."),
    "PERCIVAL_KEYSTORE_DIR": (None, "paths", "Folder for the local key store; unset = the app's support folder."),
    "PERCIVAL_VOLUMES_ROOT": (None, "paths", "Where external drives are mounted; unset = /Volumes."),
    "PERCIVAL_FS_SEARCH": (None, "paths", "Folders to search for FreeSurfer, separated by the path separator; unset = the built-in list."),

    # --- detector switches (read by scripts/detect_css.py, which is locked) --------
    "CSS_RANK": ("v4", "detector", "Candidate ranking rule set."),
    "CSS_V53": ("", "detector", "1 = v5.3 rule set."),
    "CSS_CONF": ("", "detector", "1 = confidence layer on."),
    "CSS_CONF_ALLOW_OPTIMISTIC": ("", "detector", "1 = allow the optimistic confidence setting."),
    "CSS_CONF_GUARD": ("1", "detector", "0 = turn the confidence guard off."),
    "CSS_E12_INPUTS": ("", "detector", "1 = E12 rule uses its extra inputs."),
    "CSS_E22_PIECES": ("1", "detector", "With CSS_V53=1: 0 = E22 on the merged object instead of its pieces."),
    "CSS_KEEP_ALL": ("", "detector", "1 = keep every candidate (no exclusions)."),
    "CSS_MIXED_REVIEW": ("", "detector", "1 = mixed review output."),
    "CSS_USE_MIMIC": ("", "detector", "1 = mimic layer on."),
    "CSS_SATO_LEGACY": (None, "detector", "1 = v4.17 vessel filter, for before/after comparisons."),
    "CSS_SLICE_GATE": ("", "detector", "legacy = old slice gate."),
    "CSS_SOFT_RULES": ("", "detector", "1 = soft rules."),
    "CSS_SOFT_RULES_ORDER": ("", "detector", "With soft rules: 1 = ordered soft rules."),
    "CSS_SOFT_E1_CORE": ("", "detector", "With soft rules: 1 = soft E1 core."),
    "CSS_SOFT_GATES": ("", "detector", "1 = soft gates (also read by albus_measure)."),
    "CSS_STRUCT": ("", "detector", "1 = structure features."),
    "CSS_STRUCT_BALL_CTX": ("0.3", "detector", "Structure feature: ball context."),
    "CSS_STRUCT_TUBE_CONT": ("3.0", "detector", "Structure feature: tube continuity (mm)."),
    "CSS_STRUCT_TUBE_COS": ("0.5", "detector", "Structure feature: tube direction cosine."),
    "CSS_SYLV_FRAC": ("0.2", "detector", "Sylvian zone fraction."),
    "CSS_ZONE2": ("", "detector", "1 = second zone rule."),
    "CSS_ZONE2_FRAC": ("0", "detector", "Second zone fraction (0 = E26 off)."),
    "CSS_ZONE_WM_MM": ("", "detector", "White-matter zone distance in mm (empty = 0)."),
    "CSS_3D_SEEDS": ("", "detector", "1 = 3-D seeds."),
    "CSS_ALLOW_ORIENT": (None, "detector", "1 = accept an unusual slice orientation."),
    "CSS_EXP": ("", "detector", "Experiment id for detect_css_exp."),
    "CSS_SURFACE_ZONE": ("", "detector", "No longer read; still recorded in every run manifest (detect_css.active_switches)."),

    # --- quality checks -------------------------------------------------------------
    "CSS_QC_STRICT": (None, "quality", "1 = stop on failed quality checks instead of warning."),
    "CSS_ALLOW_BAD_REG": ("", "quality", "1 = score even when registration QC failed."),

    # --- review screens -------------------------------------------------------------
    "CSS_REVIEWER": ("", "review", "Reviewer name when --reviewer is not given."),
    "CSS_REVIEW_BUDGET": ("50", "review", "Candidates shown per study in review."),
    "CSS_REVIEW_TEST": (None, "review", "Set = non-interactive plotting (tests)."),
    "CSS_TRAIN_REVIEW": ("", "review", "1 = training review mode."),
    "CSS_STUDY_LABELS": ("", "review", "JSON map of study labels to show."),
    "CSS_NO_PRELOAD": (None, "review", "1 = do not preload the next study."),
    "CSS_APP_PORT": ("", "review", "Port of the main app, for links back from review."),

    # --- app ------------------------------------------------------------------------
    "CSS_EXPERIMENTAL": (None, "app", "1 = show experimental screens."),
    "CSS_WATCH_S": ("30", "app", "Seconds between folder checks."),
    "CSS_LEARN_MIN": ("", "app", "Minimum reviewed studies before training is offered (empty = built-in)."),
    "CSS_PERCIVAL_EPOCHS": ("30", "app", "Image model training epochs."),
    "CSS_PERCIVAL_D2": ("1", "app", "0 = evaluate the locked test cohort inside each training cycle; default 1 drops it (D2)."),
    "CSS_PERCIVAL_STALL_S": (None, "app", "Seconds before a training stage counts as stalled; unset = per-stage limits."),
    "CSS_TRAIN_GATE": (None, "app", "off = skip the training gate on all-synthetic data (tests)."),
    "PERCIVAL_APP_BUNDLE": ("", "app", "Path of the installed app bundle."),
    "PERCIVAL_APP_STARTUP": (None, "app", "1 = run app start-up steps on import."),

    # --- test hooks (never set in real use) -------------------------------------------
    "CSS_APP_FAKE_RUN": (None, "test", "1 = simulate pipeline steps."),
    "CSS_APP_FAKE_FAIL": (None, "test", "Step code to fail in a simulated run."),
    "CSS_APP_FAKE_STEP_S": ("0.3", "test", "Seconds per simulated step."),
    "CSS_PERCIVAL_FIRST_ACTIVE": (None, "test", "1 = make the first model active."),
    "CSS_FREEVIEW_DRYRUN": (None, "test", "1 = do not open Freeview."),
    "CSS_USCORE_DEMO": (None, "test", "1 = synthetic demo studies only (SYN prefix)."),
    "CSS_USCORE_MANIFEST": (None, "test", "Manifest for the synthetic demo split."),
    "CSS_EXFAT_STRICT": ("", "test", "1 = strict exFAT copy checks."),
    "PERCIVAL_TEST_ISOLATION": (None, "test", "1 = tests run in an isolated home."),
    "PERCIVAL_TEST_CRASH_AT": (None, "test", "Transfer crash point to simulate."),
    "PERCIVAL_TEST_FAIL_AT": (None, "test", "Transfer failure point to simulate."),
    "PERCIVAL_TEST_SLOW_AT": (None, "test", "Transfer slow point to simulate."),
}

# System variables Percival reads but does not own.
SYSTEM = ("PATH", "USER", "HOME")

_UNSET = object()


def get(name, default=_UNSET):
    """The setting's value, or its registered default (or the default given here)."""
    if name not in SETTINGS:
        raise KeyError(f"{name} is not a Percival setting; add it to percival_settings.SETTINGS")
    return os.environ.get(name, SETTINGS[name][0] if default is _UNSET else default)


def flag(name):
    """True when the setting is '1'."""
    return get(name) == "1"


def project_base():
    """The project folder for scripts: CSS_BASE, or ~/css_project."""
    return os.environ.get("CSS_BASE", os.path.expanduser(SETTINGS["CSS_BASE"][0]))


_HERE = os.path.dirname(os.path.abspath(__file__))


def version():
    """The one Percival version, from scripts/VERSION (first word pair, e.g. 'v5.26 Percival')."""
    try:
        with open(os.path.join(_HERE, "VERSION"), encoding="utf-8") as f:
            return f.read().split("(")[0].strip()
    except FileNotFoundError:
        return "unknown"


def describe():
    """All settings as text, grouped by area."""
    out, area = [], None
    for k, (d, a, h) in SETTINGS.items():
        if a != area:
            out.append(f"\n[{a}]"); area = a
        out.append(f"{k} = {'(unset)' if d is None else repr(d)}  {h}")
    return "\n".join(out).strip()


if __name__ == "__main__":
    print(describe())
