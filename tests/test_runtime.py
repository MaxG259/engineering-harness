import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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

    def test_handoff_detects_untracked_drift(self):
        flags = self.base / "flags.json"
        flags.write_text('{"features":{"quality_guardrails":true}}', encoding="utf8")
        packet = self.base / "handoff.json"
        data = h.read_json(Path(__file__).resolve().parents[1] / "examples/handoff.json")
        data["revision"] = h.quality_fingerprint(self.repo)
        packet.write_text(json.dumps(data), encoding="utf8")
        args = ["--flags", str(flags), "validate", "handoff", str(packet)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(h.main(args + ["--root", str(self.repo)]), 0)
            (self.repo / "new.py").write_text("changed", encoding="utf8")
            self.assertNotEqual(h.main(args + ["--root", str(self.repo)]), 0)
            self.assertEqual(h.main(args), 0)

    def capture(self, *commands, tail=0):
        checks = [{"id": f"../{i}", "argv": [sys.executable, "-c", command] if command
                   else [str(self.base / "missing")], "timeout": 1 if "sleep" in command else 20}
                  for i, command in enumerate(commands)]
        config = self.base / "config.json"
        config.write_text(json.dumps({"checks": checks}), encoding="utf-8")
        output = io.StringIO()
        # Windows CI may lack E:. Substitute only the directory allocation in that case.
        with contextlib.ExitStack() as stack:
            if os.name == "nt" and self.base.drive.lower() != "e:":
                folder = self.base / "gate-ci"
                folder.mkdir()
                stack.enter_context(mock.patch.object(h, "gate_directory", return_value=folder))
            stack.enter_context(contextlib.redirect_stdout(output))
            result = h.main(["gate", "--root", str(self.repo), "--config", str(config),
                             "--execute", "--log-dir", str(self.base), "--tail-bytes", str(tail)])
        if result == 2:
            return result, None, None, output.getvalue()
        folder, = self.base.glob("gate-*")
        report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        return result, report, folder, output.getvalue()

    def test_capture_pass(self):
        result, report, folder, output = self.capture("import sys; print('private'); print('err', file=sys.stderr)")
        self.assertEqual((result, report["status"]), (0, "PASS"))
        self.assertEqual(report["revision"], h.quality_fingerprint(self.repo))
        check, = report["checks"]
        self.assertEqual(check["exit_code"], 0)
        self.assertGreaterEqual(check["duration_ms"], 0)
        self.assertEqual([(folder / name).read_text().strip() for name in check["logs"]], ["private", "err"])
        self.assertNotIn("private", output + json.dumps(report))

    def test_capture_failures(self):
        result, report, folder, output = self.capture(
            "import sys; sys.stdout.buffer.write(b'x'*2000000+b'end'); sys.exit(7)",
            "", "import time; time.sleep(20)", "pass", tail=8)
        self.assertEqual((result, report["status"]), (1, "FAIL"))
        self.assertEqual([(c["status"], c["exit_code"]) for c in report["checks"]],
                         [("FAIL", 7), ("UNAVAILABLE", None), ("TIMEOUT", None), ("NOT_RUN", None)])
        self.assertEqual((folder / "0.stdout.log").stat().st_size, 2000003)
        self.assertIn("xxxxxend", output)
        self.assertNotIn("xxxxxx", output)

    def test_capture_dirty_change(self):
        path = self.repo / "tracked"
        path.write_bytes(b"base")
        subprocess.run(["git", "-C", str(self.repo), "add", "tracked"], check=True)
        path.write_bytes(b"dirty")
        result, report, _, _ = self.capture("from pathlib import Path; Path('tracked').write_bytes(b'changed')")
        self.assertEqual((result, report["checks"][0]["exit_code"]), (1, 0))
        self.assertNotEqual(report["revision"], report["end_revision"])

    def test_capture_log_error(self):
        with mock.patch.object(h.os, "fsync", side_effect=OSError):
            result, report, _, _ = self.capture("pass", "pass")
        self.assertEqual(result, 1)
        self.assertEqual([x["status"] for x in report["checks"]], ["LOG_ERROR", "NOT_RUN"])

    def test_report_replace_error(self):
        with mock.patch.object(Path, "replace", side_effect=OSError), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.capture("pass")[0], 2)
        self.assertFalse(list(self.base.glob("gate-*/report.json")))

    def test_quality_capture(self):
        revision = h.quality_fingerprint(self.repo)
        config = dict(baseline=h.preflight(self.repo)["head"], allowed_paths=["src/"],
                      acceptance_ids=["A"], gate_groups={"regression": [
                          {"id": "single", "argv": [sys.executable, "-c", "pass"]}]})
        evidence = dict(revision=revision, checks=[
            dict(id="A", status="PASS", revision=revision, evidence="ref")])
        directory = self.base / "quality"
        directory.mkdir()
        with mock.patch.object(h, "gate_directory", return_value=directory), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(h.quality_gate(self.repo, config, evidence, True,
                                            "verification", self.base), 0)
        report = json.loads((directory / "report.json").read_text())
        self.assertEqual((report["revision"], report["status"]), (revision, "PASS"))

    def test_capture_interrupt(self):
        original = subprocess.run
        def interrupt(argv, **kwargs):
            if argv[0] == sys.executable:
                raise KeyboardInterrupt
            return original(argv, **kwargs)
        with mock.patch.object(subprocess, "run", side_effect=interrupt):
            result, report, _, _ = self.capture("pass", "pass")
        self.assertEqual((result, report["status"]), (130, "INTERRUPTED"))
        self.assertEqual(report["checks"][1]["status"], "NOT_RUN")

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
