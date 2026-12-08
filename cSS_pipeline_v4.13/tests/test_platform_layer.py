"""Isolated unit tests for platform_layer/ (cross-platform Mac + Windows Server)."""
import os
import tempfile
import unittest
from unittest.mock import patch

import platform_layer
from platform_layer import fs_ops, notify, paths, service, storage, tools_runner


class TestPlatformLayerPaths(unittest.TestCase):
    def test_wsl_path_translation(self):
        self.assertEqual(paths.to_wsl_path(r"C:\Percival\work"), "/mnt/c/Percival/work")
        self.assertEqual(paths.to_wsl_path("D:\\"), "/mnt/d")
        self.assertEqual(paths.to_wsl_path("/tmp/foo"), "/tmp/foo")

    def test_resolve_project_base_env(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.dict(os.environ, {"CSS_BASE": td}):
                self.assertEqual(paths.resolve_project_base(), os.path.abspath(td))

    def test_app_support_dir_non_empty(self):
        d = paths.app_support_dir("Percival Dev")
        self.assertTrue(d.endswith("Percival Dev"))


class TestPlatformLayerFsOps(unittest.TestCase):
    def test_verified_copy_and_clone_or_copy(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "a.bin")
            dst = os.path.join(td, "sub", "b.bin")
            with open(src, "wb") as f:
                f.write(b"percival-test-payload-12345")
            mode = fs_ops.clone_or_copy_file(src, dst)
            self.assertIn(mode, ("apfs_clone", "verified_copy"))
            with open(dst, "rb") as f:
                self.assertEqual(f.read(), b"percival-test-payload-12345")

    def test_clone_or_copy_tree(self):
        with tempfile.TemporaryDirectory() as td:
            src_dir = os.path.join(td, "src")
            dst_dir = os.path.join(td, "dst")
            os.makedirs(os.path.join(src_dir, "nested"), exist_ok=True)
            with open(os.path.join(src_dir, "nested", "x.txt"), "w", encoding="utf-8") as f:
                f.write("hello")
            mode = fs_ops.clone_or_copy_tree(src_dir, dst_dir)
            self.assertIn(mode, ("apfs_clone", "verified_copy"))
            with open(os.path.join(dst_dir, "nested", "x.txt"), "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), "hello")

    def test_atomic_replace(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = os.path.join(td, "f.tmp")
            dst = os.path.join(td, "f.json")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write('{"ok": true}')
            fs_ops.atomic_replace(tmp, dst)
            self.assertTrue(os.path.isfile(dst))
            self.assertFalse(os.path.exists(tmp))


class TestPlatformLayerStorageAndTools(unittest.TestCase):
    def test_share_health_and_free_space(self):
        with tempfile.TemporaryDirectory() as td:
            h = storage.share_health(td)
            self.assertTrue(h["ok"])
            self.assertTrue(h["exists"])
            self.assertTrue(h["writable"])
            self.assertGreater(h["free_bytes"], 0)

    def test_build_tool_command_windows_wsl_wrapper(self):
        with patch("platform_layer.tools_runner.sys.platform", "win32"):
            cmd = tools_runner.build_tool_command(
                "mri_synthseg",
                ["--i", r"C:\data\in.nii.gz", "--o", r"C:\data\out.nii.gz", "--cpu"],
                freesurfer_home="/usr/local/freesurfer/8.0.0",
                distro="Ubuntu",
            )
        self.assertEqual(cmd[:5], ["wsl.exe", "-d", "Ubuntu", "--", "bash"])
        self.assertIn("CUDA_VISIBLE_DEVICES=''", cmd[-1])
        self.assertIn("/mnt/c/data/in.nii.gz", cmd[-1])
        self.assertIn("/mnt/c/data/out.nii.gz", cmd[-1])

    def test_resume_interrupted_jobs(self):
        pats = [
            {"code": "SYN001", "status": "running", "step": "recon", "pm_run": 1},
            {"code": "SYN002", "status": "done"},
        ]
        n = service.resume_interrupted_jobs(pats)
        self.assertEqual(n, 1)
        self.assertEqual(pats[0]["status"], "waiting")
        self.assertNotIn("pm_run", pats[0])
        self.assertEqual(pats[1]["status"], "done")

    def test_notify_logger_non_darwin(self):
        msgs = []
        with patch("platform_layer.notify.sys.platform", "win32"):
            ok = notify.send_notification("Percival", "Run finished", logger=msgs.append)
        self.assertTrue(ok)
        self.assertEqual(msgs, ["[Percival] Run finished"])


if __name__ == "__main__":
    unittest.main()
