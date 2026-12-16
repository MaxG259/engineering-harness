import importlib.util
import pathlib
import unittest
import tempfile
import subprocess
from contextlib import redirect_stdout
import io

spec = importlib.util.spec_from_file_location("harness_quality", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "harness.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

class QualityTests(unittest.TestCase):
    def test_spec(self):
        config = {"acceptance_ids": ["A", "B"]}
        rows = [dict(id=i, status="PASS", revision="R", evidence="ref") for i in ("A", "B")]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(h.spec_check(config, {"checks": rows}, "R"), 0)
            self.assertEqual(h.spec_check(config, {"checks": rows[:1]}, "R"), 1)
            self.assertEqual(h.spec_check(config, {"checks": rows}, "S"), 1)
            rows[1]["status"] = "FAIL"
            self.assertEqual(h.spec_check(config, {"checks": rows}, "R"), 1)

    def test_scope(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = pathlib.Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args]).decode().strip()
            git("init")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            (root / "a").write_text("a")
            git("add", "a")
            git("commit", "-m", "baseline")
            config = dict(baseline=git("rev-parse", "HEAD"), allowed_paths=["a"], protected_paths=[])
            (root / "a").write_text("b")
            self.assertEqual(h.scope_check(root, config), 0)
            (root / "b").write_text("b")
            self.assertEqual(h.scope_check(root, config), 1)
            (root / "b").unlink()
            config["protected_paths"] = ["a"]
            self.assertEqual(h.scope_check(root, config), 1)
