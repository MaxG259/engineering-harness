import subprocess
import sys
import tempfile
import unittest
import json
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import telemetry

class TelemetryTest(unittest.TestCase):
    def create_checkout(self, root):
        checkout = root / "harness"
        subprocess.run(["git", "init", "-q", str(checkout)], check=True)
        commit = ["git", "-C", str(checkout), "-c", "user.name=Test",
                  "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
                  "commit", "-q", "--allow-empty", "-m", "fixture"]
        subprocess.run(commit, check=True)
        return checkout, commit

    def test_checkpoint_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"rollout.jsonl"
            c=telemetry.connect(Path(tmp)/"usage.sqlite")
            event={"type":"token_usage_record","payload":{"session_id":"s","turn_id":"t","response_id":"r","model":"m","usage":{"input_tokens":10,"output_tokens":2,"cached_input_tokens":8}}}
            line=json.dumps(event).encode()+b"\n"
            p.write_bytes(line+line[:-1])
            self.assertEqual(telemetry.scan(c,p,"s"),len(line))
            with p.open("ab") as f:f.write(b"\n")
            self.assertEqual(telemetry.scan(c,p,"s"),2*len(line))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM telemetry_usage").fetchone()[0],1)
            p.write_bytes(b"x"+p.read_bytes()[1:])
            with self.assertRaises(ValueError):telemetry.scan(c,p,"s")
            c.close()

    def test_interleaved_unknown_events_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"rollout.jsonl"
            c=telemetry.connect(Path(tmp)/"usage.sqlite")
            event={"type":"token_usage_record","payload":{"session_id":"s","turn_id":"t","response_id":"r","model":"m","usage":{"input_tokens":10,"output_tokens":2,"cached_input_tokens":8}}}
            events=[{"type":"tool_event","payload":{}},event,{"type":"hook_event","payload":{}},event,{"type":"event_msg","payload":{"type":"task_complete","turn_id":"t"}}]
            p.write_text("".join(json.dumps(e)+"\n" for e in events),encoding="utf-8")
            telemetry.scan(c,p,"s")
            telemetry.scan(c,p,"s")
            self.assertEqual(c.execute("SELECT COUNT(*),SUM(inp),SUM(out),SUM(cached) FROM telemetry_usage").fetchone(),(1,10,2,8))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM telemetry_done").fetchone()[0],1)
            c.close()

    def test_missing_model_preserves_counts_but_blocks_finish(self):
        with tempfile.TemporaryDirectory() as tmp, closing(telemetry.connect(Path(tmp) / "usage.db")) as c:
            root = Path(tmp)
            checkout, _ = self.create_checkout(root)
            telemetry.start(c, "run", "project", "task", "cohort", checkout)
            telemetry.bind(c, "run", "s", "t", "primary", "UNKNOWN")
            inventory = root / "inventory.json"
            inventory.write_text(json.dumps([dict(session="s", turn="t", agent="primary")]), encoding="utf8")
            path = root / "turn.jsonl"
            usage = dict(input_tokens=10, cached_input_tokens=8, output_tokens=2)
            records = [
                dict(type="token_usage_record", payload=dict(session_id="s", turn_id="t", response_id="r", usage=usage)),
                dict(type="event_msg", payload=dict(type="task_complete", turn_id="t")),
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf8")
            telemetry.scan(c, path, "s")
            telemetry.scan(c, path, "s")
            summary = telemetry.summary(c, "run")
            self.assertEqual(summary["coverage"], "UNKNOWN")
            self.assertEqual(summary["completed_usage"][0]["input_tokens"], 10)
            self.assertEqual(telemetry.verify(c, "run", checkout, inventory)["model_mismatches"], 1)
            with self.assertRaisesRegex(ValueError, "verification"):
                telemetry.finish(c, "run", checkout, inventory)

    def test_coordinator_checkpoint_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "observations.json"
            with closing(telemetry.connect(root / "usage.sqlite")) as c:
                checkout, commit = self.create_checkout(root)
                telemetry.start(c, "run", "project", "task", "cohort", checkout)
                inventory = root / "inventory.json"
                turns = [{"session": name, "turn": "turn", "agent": name}
                         for name in ("primary", "worker")]
                inventory.write_text(json.dumps(turns), encoding="utf-8")
                args = (c, "run", checkout, inventory)
                for session, phase in (("primary", "implementation"), ("worker", "review")):
                    telemetry.stage(c, "run", phase)
                    telemetry.bind(c, "run", session, "turn", session, "fixture-model")
                    event = {
                        "type": "token_usage_record", "payload": {
                            "session_id": session, "turn_id": "turn", "response_id": "response",
                            "model": "fixture-model", "usage": {
                                "input_tokens": 10, "output_tokens": 2, "cached_input_tokens": 8,
                            },
                        },
                    }
                    completed = {"type": "event_msg", "payload": {
                        "type": "task_complete", "session_id": session, "turn_id": "turn",
                    }}
                    path = root / (session + ".jsonl")
                    line = json.dumps(event) + "\n"
                    path.write_text(line, encoding="utf-8")
                    telemetry.scan(c, path, session)
                    with self.assertRaisesRegex(ValueError, "missing completed usage"):
                        telemetry.finish(*args)
                    path.write_text(line + json.dumps(completed) + "\n", encoding="utf-8")
                    telemetry.scan(c, path, session)
                    telemetry.scan(c, path, session)
                    if session == "primary":
                        self.assertEqual(telemetry.verify(*args)["missing_bindings"], 1)
                        with self.assertRaisesRegex(ValueError, "verification"):
                            telemetry.finish(*args)
                        with self.assertRaisesRegex(ValueError, "finish run first"):
                            telemetry.export(c, "run", store)
                self.assertTrue(telemetry.verify(*args)["ready_for_review"])
                for invalid in ([], turns[:1], turns + turns, [dict(turns[0], agent="other"), turns[1]]):
                    inventory.write_text(json.dumps(invalid), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        telemetry.finish(*args)
                inventory.write_text(json.dumps(turns), encoding="utf-8")
                dirty = checkout / "extra.txt"
                dirty.write_text("changed", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "verification"):
                    telemetry.finish(*args)
                dirty.unlink()
                with c:
                    c.execute("UPDATE telemetry_usage SET model='different' WHERE session='worker'")
                self.assertEqual(telemetry.verify(*args)["model_mismatches"], 1)
                with self.assertRaisesRegex(ValueError, "verification"):
                    telemetry.finish(*args)
                with c:
                    c.execute("UPDATE telemetry_usage SET model='fixture-model'")
                subprocess.run(commit, check=True)
                self.assertFalse(telemetry.verify(*args)["revision_matches"])
                with self.assertRaisesRegex(ValueError, "verification"):
                    telemetry.finish(*args)
                subprocess.run(["git", "-C", str(checkout), "checkout", "-q", "HEAD~1"], check=True)
                telemetry.finish(*args)
                retro = root / "retro.json"
                extra = {"metrics": {"input_tokens": 0}, "quality": dict.fromkeys(telemetry.QUALITY),
                         "patterns": ["verification_gap"]}
                retro.write_text(json.dumps(extra), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "cannot override"):
                    telemetry.export(c, "run", store, retro)
                extra["metrics"] = {"retries": 1}
                retro.write_text(json.dumps(extra), encoding="utf-8")
                self.assertTrue(telemetry.export(c, "run", store, retro))
                self.assertFalse(telemetry.export(c, "run", store, retro))
                from harness import Invalid
                with self.assertRaises(Invalid):
                    telemetry.export(c, "run", store)
            metrics = json.loads(store.read_text(encoding="utf-8"))["runs"][0]["metrics"]
            self.assertEqual(metrics["retries"], 1)
            self.assertEqual((metrics["input_tokens"], metrics["output_tokens"],
                              metrics["cached_input_tokens"]), (20, 4, 16))
