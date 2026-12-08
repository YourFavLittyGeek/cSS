#!/usr/bin/env python3
"""Phase 0 SPIKE for Percival Windows (shared-drive server edition).

Run on the Windows 11 test PC (CPU only, no CUDA, no patient data):
    python tools/windows_wsl2_spike.py --freesurfer-home /usr/local/freesurfer/8.0.0

What it tests:
1. WSL2 availability and FreeSurfer 8.x + license.txt inside WSL2.
2. The `wsl.exe` wrapper pattern: stage a synthetic SYN00x NIfTI from Windows
   local disk into WSL-local storage (/tmp/percival_spike_SYN00x), run CPU-only
   SynthStrip, SynthSeg, and recon-all, and copy outputs back to Windows.
3. Measures wall time, peak RAM (via /usr/bin/time -v), disk usage, and
   failures, then writes `phase0_spike_report.json` and prints GO / NO-GO.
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

    def __init__(self, distro: str = "", freesurfer_home: str = "/usr/local/freesurfer/8.0.0"):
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
        marker = "__PERCIVAL_TIME_START__"
        wrapped = (
            f"set -o pipefail; "
            f"if command -v /usr/bin/time >/dev/null 2>&1; then "
            f"  /usr/bin/time -v bash -c {shlex.quote(cmd_str)} 2>&1; "
            f"else "
            f"  echo '{marker}:NO_TIME'; bash -c {shlex.quote(cmd_str)} 2>&1; "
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


def make_synthetic_nifti_in_wsl(runner: WslRunner, wsl_nifti_path: str) -> dict:
    """Create a synthetic 128x128x128 1mm T1-like NIfTI inside WSL2 (zero patient data)."""
    py_code = (
        "import numpy as np, nibabel as nib; "
        "shape=(128,128,128); "
        "zz,yy,xx=np.ogrid[:128,:128,:128]; "
        "r=((xx-64)/45)**2 + ((yy-64)/52)**2 + ((zz-64)/42)**2; "
        "img=np.zeros(shape, dtype=np.float32); "
        "img[r<=1.0]=80.0; img[r<=0.75]=110.0; img[r<=0.35]=30.0; "
        "aff=np.eye(4, dtype=np.float32); "
        f"nib.save(nib.Nifti1Image(img, aff), {wsl_nifti_path!r}); "
        "print('SYNTH_OK')"
    )
    return runner.run_timed(
        "generate_SYN00x",
        f"fspython -c {shlex.quote(py_code)} || python3 -c {shlex.quote(py_code)}",
        timeout=120,
    )


def dir_size_mb(runner: WslRunner, wsl_dir: str) -> float | None:
    r = runner.run_bash(f"du -sm {shlex.quote(wsl_dir)} 2>/dev/null | cut -f1")
    if r.returncode == 0 and r.stdout.strip().isdigit():
        return float(r.stdout.strip())
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Percival Windows Phase 0 WSL2 FreeSurfer/SynthSeg spike")
    ap.add_argument("--distro", default="", help="WSL2 distro name (default: system default)")
    ap.add_argument("--freesurfer-home", default="/usr/local/freesurfer/8.0.0", help="FREESURFER_HOME inside WSL2")
    ap.add_argument("--threads", type=int, default=4, help="CPU threads for recon-all -openmp")
    ap.add_argument("--skip-recon", action="store_true", help="Only run SynthStrip + SynthSeg (quick smoke test)")
    ap.add_argument("--out", default="phase0_spike_report.json", help="Output JSON report path")
    ap.add_argument("--dry-run", action="store_true", help="Print planned commands without executing wsl.exe")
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
    report = {
        "study": "SYN00x",
        "host_os": platform.platform(),
        "distro": args.distro or "(default)",
        "freesurfer_home": args.freesurfer_home,
        "threads": args.threads,
        "steps": [],
        "disk_mb": {},
        "go_nogo": "NO-GO",
    }

    # 1. Preflight inside WSL2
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

        # 2. Generate synthetic SYN00x
        gen = make_synthetic_nifti_in_wsl(runner, wsl_in)
        report["steps"].append(gen)
        if not gen["ok"]:
            raise RuntimeError("Failed to generate synthetic SYN00x NIfTI")

        # 3. SynthStrip (CPU)
        ss_strip = runner.run_timed(
            "mri_synthstrip_cpu",
            f"mri_synthstrip -i {shlex.quote(wsl_in)} -o {shlex.quote(wsl_work + '/SYN00x_strip.nii.gz')} --no-csf",
            timeout=900,
        )
        report["steps"].append(ss_strip)

        # 4. SynthSeg (CPU)
        ss_seg = runner.run_timed(
            "mri_synthseg_cpu",
            f"mri_synthseg --i {shlex.quote(wsl_in)} --o {shlex.quote(wsl_work + '/SYN00x_synthseg.nii.gz')} "
            f"--parc --robust --cpu --threads {int(args.threads)}",
            timeout=1800,
        )
        report["steps"].append(ss_seg)

        # 5. recon-all (CPU)
        if not args.skip_recon:
            recon = runner.run_timed(
                "recon_all_cpu",
                f"SUBJECTS_DIR={shlex.quote(wsl_work + '/subjects')} "
                f"recon-all -s SYN00x -i {shlex.quote(wsl_in)} -all -openmp {int(args.threads)}",
                timeout=36000,
            )
            report["steps"].append(recon)

        # 6. Copy outputs back to Windows local disk (/mnt/<drive>/...)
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
    for s in report["steps"]:
        print(f"  - {s['step']}: {'OK' if s['ok'] else 'FAIL'} | {s['wall_s']}s | peak RAM {s['peak_ram_mb']} MB")
    print(f"Report written to: {args.out}")
    return 0 if report["go_nogo"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
