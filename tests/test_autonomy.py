import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import compare_vitest
import harness
import telemetry


class AutonomyTests(unittest.TestCase):
    def test_readback_requires_live_matching_fields(self):
        expected = {"days": 5, "discount": None, "enabled": False}
        config = {"acceptance_ids": ["save"], "readback_checks": {
            "save": {"environment": "qa", "expected": expected}}}
        saved = dict(id="save", status="PASS", revision="r", evidence="write")
        live = dict(saved, environment="qa", mode="live", readback=expected, evidence="get")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            def verify(*rows):
                return harness.spec_check(config, {"checks": [saved, *rows]}, "r")
            self.assertEqual(verify(live), 0)
            self.assertEqual(verify(), 1)
            for change in (dict(mode="fixture"), dict(environment="other"), dict(revision="old"),
                           dict(readback=dict(expected, days=None)), dict(readback=dict(expected, enabled=0)),
                           dict(readback={"days": 5, "enabled": False})):
                self.assertEqual(verify(dict(live, **change)), 1)
            self.assertEqual(verify(live, dict(live, mode="intercepted")), 1)

    def test_visual_recheck(self):
        config = {"acceptance_ids": ["a"], "visual_checks": {"a": {"menu": "390", "return": "1440"}}}
        mobile = dict(id="a", scenario="menu", status="PASS", revision="r", viewport="390",
                      reference="v2", inspection="menu remains open", evidence="narrow.png")
        desktop = dict(mobile, scenario="return", viewport="1440", evidence="wide.png")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            def verify(*rows):
                return harness.spec_check(config, {"checks": list(rows)}, "r")
            self.assertEqual(verify(mobile, desktop), 0)
            self.assertEqual(verify(mobile), 1)
            self.assertEqual(verify(mobile, dict(desktop, revision="old")), 1)
            for change in (dict(viewport="390"), dict(evidence="narrow.png"), dict(inspection="")):
                with self.assertRaises(harness.Invalid):
                    verify(mobile, dict(desktop, **change))

    def test_bound_usage(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.closing(
                telemetry.connect(Path(tmp) / "usage.db")) as db:
            db.execute("INSERT INTO telemetry_runs VALUES ('r','p','t','sha','c','spec',0)")
            db.execute("INSERT INTO telemetry_bindings VALUES ('codex','s','t','r','spec','a','m')")
            db.execute("INSERT INTO telemetry_usage VALUES ('codex','s','x','t','m',10,2,7)")
            self.assertEqual(telemetry.summary(db, "r")["coverage"], "UNKNOWN")
            db.execute("INSERT INTO telemetry_done VALUES ('codex','s','t')")
            result = telemetry.summary(db, "r")
            self.assertEqual(result["coverage"], "BOUND_ONLY")
            self.assertEqual(result["completed_usage"][0]["uncached_input_tokens"], 3)
            self.assertTrue(db.in_transaction)

    def test_summary_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.db"
            with contextlib.closing(telemetry.connect(path)) as reader, contextlib.closing(
                    telemetry.connect(path)) as writer:
                reader.execute("PRAGMA journal_mode=WAL")
                reader.execute("INSERT INTO telemetry_runs VALUES ('r','p','t','sha','c','spec',0)")
                reader.execute("INSERT INTO telemetry_bindings VALUES ('codex','s','t','r','spec','a','m')")
                reader.commit()

                def finish_during_report(statement):
                    if "SELECT b.phase" in statement:
                        reader.set_trace_callback(None)
                        writer.execute("INSERT INTO telemetry_usage VALUES ('codex','s','x','t','m',10,2,7)")
                        writer.execute("INSERT INTO telemetry_done VALUES ('codex','s','t')")
                        writer.commit()

                reader.set_trace_callback(finish_during_report)
                result = telemetry.summary(reader, "r")
                self.assertEqual(result["measured_turns"], 0)
                self.assertEqual(result["completed_usage"], [])
                self.assertEqual(telemetry.summary(reader, "r")["measured_turns"], 1)

    def bundle(self, folder, failures, mode="source", last="passed", complete=True):
        folder.mkdir(exist_ok=True)
        status = "FAIL" if failures else "PASS"
        check = dict(id="tests", status=status, exit_code=int(bool(failures)))
        gate = dict(status=status, revision="r", end_revision="r", checks=[check])
        meta = dict(command="unit", mode=mode, environment="env", config="cfg", dependencies="deps",
                    fixtures="data", check="tests", complete=complete, revision="r", root=str(folder))
        cases = [dict(fullName=str(i), status="failed" if i < failures else "passed",
                      failureMessages=[str(folder / "test.js")]) for i in range(20)]
        cases[-1]["status"] = last
        suite = dict(name=str(folder / "test.js"), assertionResults=cases,
                     status="failed" if failures else "passed")
        data = dict(testResults=[suite], numTotalTests=20, numFailedTests=failures,
                    numPassedTests=20-failures-int(last != "passed"), success=not failures)
        for name, value in (("report", gate), ("comparison", meta), ("vitest", data)):
            (folder / (name + ".json")).write_text(json.dumps(value), encoding="utf8")

    def test_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, current = Path(tmp) / "base", Path(tmp) / "current"
            self.bundle(base, 16)
            self.bundle(current, 19)
            result = compare_vitest.compare(base, current)
            self.assertEqual((len(result["shared"]), len(result["new"])), (16, 3))
            for folder in (base, current):
                path = folder / "vitest.json"
                data = json.loads(path.read_text(encoding="utf8"))
                data["testResults"][0]["assertionResults"][0]["failureMessages"] = [str(folder) + "-old/file"]
                path.write_text(json.dumps(data), encoding="utf8")
            self.assertEqual(len(compare_vitest.compare(base, current)["shared"]), 15)
            self.bundle(base, 0)
            self.assertEqual(len(compare_vitest.compare(base, current)["new"]), 19)
            for change in (dict(mode="compiler"), dict(complete=False), dict(last="pending")):
                self.bundle(current, 0, **change)
                with self.assertRaises(harness.Invalid):
                    compare_vitest.compare(base, current)
