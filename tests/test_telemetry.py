import sys
import tempfile
import unittest
import json
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import telemetry

class TelemetryTest(unittest.TestCase):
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

    def test_coordinator_checkpoint_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "observations.json"
            with closing(telemetry.connect(root / "usage.sqlite")) as c:
                c.execute("INSERT INTO telemetry_runs VALUES (?,?,?,?,?,?,0)",
                          ("run", "project", "task", "a" * 40, "cohort", "spec"))
                c.commit()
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
                        telemetry.finish(c, "run")
                    path.write_text(line + json.dumps(completed) + "\n", encoding="utf-8")
                    telemetry.scan(c, path, session)
                    telemetry.scan(c, path, session)
                telemetry.finish(c, "run")
                self.assertTrue(telemetry.export(c, "run", store))
                self.assertFalse(telemetry.export(c, "run", store))
            metrics = json.loads(store.read_text(encoding="utf-8"))["runs"][0]["metrics"]
            self.assertEqual((metrics["input_tokens"], metrics["output_tokens"],
                              metrics["cached_input_tokens"]), (20, 4, 16))
