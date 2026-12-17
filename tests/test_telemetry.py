import sys
import tempfile
import unittest
import json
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
