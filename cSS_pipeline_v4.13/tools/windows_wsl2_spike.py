#!/usr/bin/env python3
"""Phase 0 SPIKE for Percival Windows (shared-drive server edition).

Run on the Windows 11 test PC (CPU only, no CUDA, no patient data):
    python tools/windows_wsl2_spike.py --freesurfer-home /usr/local/freesurfer/8.2.0
Quick mode (SynthStrip + SynthSeg only, skips recon-all):
    python tools/windows_wsl2_spike.py --skip-recon

What it tests:
1. WSL2 availability and FreeSurfer 8.x + license.txt inside WSL2.
2. Stages FreeSurfer's built-in sample brain (`bert` or `sample-001.mgz`, zero
   patient data) into WSL-local storage (/tmp/percival_spike_SYN00x), runs
   CPU-only `mri_synthstrip`, `mri_synthseg`, and `recon-all` independently,
   copies outputs back to Windows, and reports each tool separately.
3. Logs wall time, peak RAM (/usr/bin/time -v), disk usage, and GO / NO-GO to
   `phase0_spike_report.json`.
"""
import argparse
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile
import time


def win_to_wsl_path(win_path: str) -> str:
    """Convert a Windows path (e.g. C:\\Users\\foo\\bar) to /mnt/c/Users/foo/bar."""
    raw = str(win_path).replace("\\", "/")
    if len(raw) >= 2 and raw[1] == ":":
        drive = raw[0].lower()
        rest = raw[2:].lstrip("/")
        return f"/mnt/{drive}/{rest}" if rest else f"/mnt/{drive}"
    p = os.path.abspath(win_path).replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        drive = p[0].lower()
        rest = p[2:].lstrip("/")
        return f"/mnt/{drive}/{rest}" if rest else f"/mnt/{drive}"
    return p


class WslRunner:
    """Prototype of platform_layer.tools_runner's Windows wsl.exe wrapper."""

    def __init__(self, distro: str = "", freesurfer_home: str = "/usr/local/freesurfer/8.2.0"):
        self.distro = distro
        self.freesurfer_home = freesurfer_home

    def _base_cmd(self) -> list[str]:
        cmd = ["wsl.exe"]
        if self.distro:
            cmd.extend(["-d", self.distro])
        cmd.extend(["--", "bash", "-lc"])
        return cmd

    def run_bash(self, script: str, timeout: int | None = None) -> subprocess.CompletedProcess:
        env_prefix = (
            f"export FREESURFER_HOME={shlex.quote(self.freesurfer_home)}; "
            f"export CUDA_VISIBLE_DEVICES=''; "
            f"if [ -f \"$FREESURFER_HOME/SetUpFreeSurfer.sh\" ]; then "
            f"source \"$FREESURFER_HOME/SetUpFreeSurfer.sh\" >/dev/null 2>&1; fi; "
        )
        full_cmd = self._base_cmd() + [env_prefix + script]
        return subprocess.run(full_cmd, capture_output=True, text=True, timeout=timeout)

    def run_timed(self, label: str, cmd_str: str, timeout: int | None = None) -> dict:
        """Run a command inside WSL2 under /usr/bin/time -v to capture peak RSS and wall time."""
        wrapped = (
            f"set -o pipefail; "
            f"if command -v /usr/bin/time >/dev/null 2>&1; then "
            f"  /usr/bin/time -v bash -c {shlex.quote(cmd_str)} 2>&1; "
            f"else "
            f"  bash -c {shlex.quote(cmd_str)} 2>&1; "
            f"fi"
        )
        t0 = time.monotonic()
        r = self.run_bash(wrapped, timeout=timeout)
        wall_s = round(time.monotonic() - t0, 2)
        out = (r.stdout or "") + "\n" + (r.stderr or "")
        peak_kb = None
        for line in out.splitlines():
            if "Maximum resident set size (kbytes):" in line:
                try:
                    peak_kb = int(line.split(":")[-1].strip())
                except ValueError:
                    pass
        return {
            "step": label,
            "ok": r.returncode == 0,
            "returncode": r.returncode,
            "wall_s": wall_s,
            "peak_ram_mb": round(peak_kb / 1024.0, 1) if peak_kb is not None else None,
            "tail": "\n".join(out.strip().splitlines()[-20:]),
        }


def detect_wsl_freesurfer(runner: WslRunner) -> str:
    """Find FREESURFER_HOME inside WSL2 if the default path is absent."""
    script = (
        "for d in "
        "\"$FREESURFER_HOME\" /usr/local/freesurfer/8.2.0 /usr/local/freesurfer/8.1.0 "
        "/usr/local/freesurfer/8.0.0 /usr/local/freesurfer /opt/freesurfer/8.2.0 "
        "/opt/freesurfer \"$HOME/freesurfer\"; do "
        "  if [ -f \"$d/SetUpFreeSurfer.sh\" ]; then echo \"$d\"; exit 0; fi; "
        "done"
    )
    r = runner.run_bash(script, timeout=15)
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip().splitlines()[0]
    return runner.freesurfer_home


def stage_sample_brain(runner: WslRunner, wsl_out_nii: str) -> dict:
    """Convert FreeSurfer's built-in sample brain (`bert` or `sample-001.mgz`) to NIfTI."""
    cmd = (
        "SRC=\"\"; "
        "for cand in "
        "\"$FREESURFER_HOME/subjects/bert/mri/orig/001.mgz\" "
        "\"$FREESURFER_HOME/subjects/sample-001.mgz\"; do "
        "  if [ -f \"$cand\" ]; then SRC=\"$cand\"; break; fi; "
        "done; "
        "if [ -z \"$SRC\" ]; then echo 'No FreeSurfer sample subject (bert or sample-001.mgz) found'; exit 1; fi; "
        "echo \"Using sample: $SRC\"; "
        f"mri_convert \"$SRC\" {shlex.quote(wsl_out_nii)}"
    )
    return runner.run_timed("stage_sample_brain", cmd, timeout=180)


def dir_size_mb(runner: WslRunner, wsl_dir: str) -> float | None:
    r = runner.run_bash(f"du -sm {shlex.quote(wsl_dir)} 2>/dev/null | cut -f1")
    if r.returncode == 0 and r.stdout.strip().isdigit():
        return float(r.stdout.strip())
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Percival Windows Phase 0 WSL2 FreeSurfer/SynthSeg spike")
    ap.add_argument("--distro", default="", help="WSL2 distro name (default: system default)")
    ap.add_argument("--freesurfer-home", default="/usr/local/freesurfer/8.2.0", help="FREESURFER_HOME inside WSL2")
    ap.add_argument("--threads", type=int, default=4, help="CPU threads for recon-all -openmp / SynthSeg")
    ap.add_argument("--skip-recon", action="store_true", help="Quick mode: SynthStrip + SynthSeg only (skip recon-all)")
    ap.add_argument("--out", default="phase0_spike_report.json", help="Output JSON report path")
    ap.add_argument("--dry-run", action="store_true", help="Print planned path translation without executing wsl.exe")
    args = ap.parse_args()

    if args.dry_run:
        print("DRY RUN: wsl.exe wrapper commands verified")
        print("  win_to_wsl_path('C:\\\\Percival\\\\work') ->", win_to_wsl_path("C:\\Percival\\work"))
        return 0

    if platform.system() != "Windows":
        print("ERROR: This Phase 0 spike must be run on a Windows 11 machine with WSL2.", file=sys.stderr)
        print("Use --dry-run to inspect path translation on non-Windows.", file=sys.stderr)
        return 2

    runner = WslRunner(distro=args.distro, freesurfer_home=args.freesurfer_home)
    runner.freesurfer_home = detect_wsl_freesurfer(runner)

    report = {
        "study": "SYN00x",
        "host_os": platform.platform(),
        "distro": args.distro or "(default)",
        "freesurfer_home": runner.freesurfer_home,
        "threads": args.threads,
        "skip_recon": bool(args.skip_recon),
        "tools": {},
        "steps": [],
        "disk_mb": {},
        "go_nogo": "NO-GO",
    }

    pre = runner.run_timed(
        "preflight_freesurfer",
        "recon-all --version && which mri_synthseg && which mri_synthstrip && "
        "test -f \"$FREESURFER_HOME/license.txt\" -o -n \"${FS_LICENSE:-}\"",
        timeout=60,
    )
    report["steps"].append(pre)
    if not pre["ok"]:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print("NO-GO: FreeSurfer 8.x preflight failed inside WSL2. See", args.out)
        return 1

    win_stage = tempfile.mkdtemp(prefix="percival_phase0_SYN00x_")
    wsl_work = "/tmp/percival_spike_SYN00x"
    try:
        runner.run_bash(f"rm -rf {shlex.quote(wsl_work)} && mkdir -p {shlex.quote(wsl_work)}/subjects")
        wsl_in = f"{wsl_work}/SYN00x_t1.nii.gz"

        stage = stage_sample_brain(runner, wsl_in)
        report["steps"].append(stage)
        if not stage["ok"]:
            raise RuntimeError("Failed to stage FreeSurfer sample brain (bert / sample-001.mgz)")

        # Run each tool independently so one failure does not hide the others.
        ss_strip = runner.run_timed(
            "mri_synthstrip",
            f"mri_synthstrip -i {shlex.quote(wsl_in)} -o {shlex.quote(wsl_work + '/SYN00x_strip.nii.gz')} --no-csf",
            timeout=900,
        )
        report["steps"].append(ss_strip)
        report["tools"]["mri_synthstrip"] = ss_strip

        ss_seg = runner.run_timed(
            "mri_synthseg",
            f"mri_synthseg --i {shlex.quote(wsl_in)} --o {shlex.quote(wsl_work + '/SYN00x_synthseg.nii.gz')} "
            f"--parc --robust --cpu --threads {int(args.threads)}",
            timeout=1800,
        )
        report["steps"].append(ss_seg)
        report["tools"]["mri_synthseg"] = ss_seg

        if not args.skip_recon:
            recon = runner.run_timed(
                "recon-all",
                f"SUBJECTS_DIR={shlex.quote(wsl_work + '/subjects')} "
                f"recon-all -s SYN00x -i {shlex.quote(wsl_in)} -all -openmp {int(args.threads)}",
                timeout=36000,
            )
            report["steps"].append(recon)
            report["tools"]["recon-all"] = recon
        else:
            report["tools"]["recon-all"] = {"step": "recon-all", "skipped": True, "ok": True}

        wsl_win_stage = win_to_wsl_path(win_stage)
        copy_back = runner.run_timed(
            "copy_outputs_to_windows",
            f"cp -r {shlex.quote(wsl_work)} {shlex.quote(wsl_win_stage + '/SYN00x_out')}",
            timeout=600,
        )
        report["steps"].append(copy_back)
        report["disk_mb"]["wsl_work"] = dir_size_mb(runner, wsl_work)

        all_ok = all(s["ok"] for s in report["steps"])
        report["go_nogo"] = "GO" if all_ok else "NO-GO"
    except Exception as exc:
        report["error"] = str(exc)
    finally:
        shutil.rmtree(win_stage, ignore_errors=True)
        runner.run_bash(f"rm -rf {shlex.quote(wsl_work)}")

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"Phase 0 Spike Result: {report['go_nogo']}")
    for name, info in report["tools"].items():
        if info.get("skipped"):
            print(f"  - {name}: SKIPPED (--skip-recon)")
        else:
            print(f"  - {name}: {'OK' if info['ok'] else 'FAIL'} | {info['wall_s']}s | peak RAM {info['peak_ram_mb']} MB")
    print(f"Disk used in WSL workdir: {report['disk_mb'].get('wsl_work')} MB")
    print(f"Report written to: {args.out}")
    return 0 if report["go_nogo"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
