import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import harness as h

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        def git(*args):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        git("init")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        git("commit", "--allow-empty", "-m", "baseline")

    def test_preflight(self):
        result = h.preflight(self.repo, artifacts=self.base / "local")
        self.assertFalse(result["dirty"])
        with self.assertRaises(h.Invalid):
            h.preflight(self.repo, branch="not-current")
        with self.assertRaises(h.Invalid):
            h.outside_git(self.repo / "local" / "state.json")
        with self.assertRaises(h.Invalid):
            h.outside_git(self.repo / ".git" / "state.json")
        child = self.repo / "subdir"
        child.mkdir()
        with self.assertRaises(h.Invalid):
            h.preflight(child)

    def test_linked_worktree(self):
        linked = self.base / "linked"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-b", "linked", str(linked)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.assertTrue((linked / ".git").is_file())
        self.assertEqual(h.preflight(linked, branch="linked")["branch"], "linked")
        with self.assertRaises(h.Invalid):
            h.outside_git(linked / "state.json")

    def test_gate_exit_and_explicit_execution(self):
        cfg = {"checks": [{"id": "pass", "argv": [sys.executable, "-c", "pass"]},
                          {"id": "fail", "argv": [sys.executable, "-c", "raise SystemExit(7)"]}]}
        with self.assertRaises(h.Invalid):
            h.run_gate(self.repo, cfg)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(h.run_gate(self.repo, cfg, execute=True), 1)
        self.assertIn("fail: FAIL (exit 7)", out.getvalue())
        with self.assertRaises(h.Invalid):
            h.run_gate(self.repo, {"checks": [cfg["checks"][0], cfg["checks"][0]]}, execute=True)

    def test_gate_stops_on_branch_drift(self):
        marker = self.base / "unexpected"
        cfg = {"checks": [
            {"id": "drift", "argv": ["git", "switch", "-c", "drift"]},
            {"id": "must-not-run", "argv": [sys.executable, "-c",
             "from pathlib import Path; Path(" + repr(str(marker)) + ").touch()"]},
        ]}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(h.run_gate(self.repo, cfg, execute=True), 1)
        self.assertIn("remaining checks not run", out.getvalue())
        self.assertFalse(marker.exists())

    def test_symlink_to_checkout(self):
        alias = self.base / "alias"
        try:
            alias.symlink_to(self.repo, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable in this environment")
        with self.assertRaises(h.Invalid):
            h.outside_git(alias / "state.json")

    def test_forms(self):
        with self.assertRaises(h.Invalid):
            h.validate("handoff", {"task_id": "x"})
        packet = {"task_id": "x", "goal": "goal", "revision": "rev", "owner": "worker",
                  "acceptance": ["test"], "allowed_paths": ["src"], "permissions": []}
        self.assertIn("Form valid", h.validate("packet", packet))
        packet["permissions"] = [{"action": "write"}]
        with self.assertRaises(h.Invalid):
            h.validate("packet", packet)

    def test_chain_order_independence_and_revision(self):
        state = {"task_id": "x", "route": "feature", "completed": [], "history": []}
        self.assertEqual(h.validate_state(state), "spec")
        def record(stage, actor="worker", revision="r"):
            return {"stage": stage, "actor": actor, "revision": revision, "evidence": "reference"}
        state["completed"] = [record("implementation")]
        with self.assertRaises(h.Invalid):
            h.validate_state(state)
        state["completed"] = [record(s) for s in h.ROUTES["feature"][:6]]
        state["completed"].append(record("review"))
        with self.assertRaises(h.Invalid):
            h.validate_state(state)
        state["completed"][-1] = record("review", "reviewer", "other")
        with self.assertRaises(h.Invalid):
            h.validate_state(state)
        state["completed"][-1] = record("review", "reviewer")
        self.assertEqual(h.validate_state(state), "finish")

    def test_runtime_state_and_rewind(self):
        path = self.base / "state.json"
        def run(*args):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return h.main(list(args))
        self.assertEqual(run("init", "--state", str(path), "--route", "small", "--task", "x"), 0)
        self.assertEqual(run("advance", "--state", str(path), "--stage", "implementation",
                             "--actor", "a", "--revision", "r", "--evidence", "e"), 2)
        for stage in ("spec", "implementation", "verification"):
            self.assertEqual(run("advance", "--state", str(path), "--stage", stage,
                                 "--actor", "a", "--revision", "r", "--evidence", "e"), 0)
        self.assertEqual(run("rewind", "--state", str(path), "--stage", "verification", "--reason", "changed"), 0)
        state = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(h.validate_state(state), "verification")
        self.assertEqual(state["history"][0]["invalidated"][0]["stage"], "verification")
        with h.state_lock(path):
            self.assertEqual(run("rewind", "--state", str(path), "--stage", "spec", "--reason", "busy"), 2)

    def test_staged_guard(self):
        self.assertTrue(h.forbidden_staged("nested/.ENV.local"))
        self.assertTrue(h.forbidden_staged("certs/private.key"))
        self.assertFalse(h.forbidden_staged(".env.example"))
        self.assertFalse(h.forbidden_staged("src/index.ts"))
        (self.repo / ".env").write_text("FAKE=example", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", ".env"], check=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(h.staged_guard(self.repo), 1)

if __name__ == "__main__":
    unittest.main()
