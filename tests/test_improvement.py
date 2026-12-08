import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import improvement as i

A, B = "a"*40, "b"*40

def run(task="t1", revision=A, run_id="r1"):
    return {"schema": 1, "task_id": task, "run_id": run_id, "harness_revision": revision,
            "cohort": "fixture-model-v1", "metrics": dict.fromkeys(i.METRICS, None),
            "quality": {"acceptance_total": 3, "acceptance_passed": 3,
                        "regressions": 0, "required_gates_passed": True},
            "patterns": ["ui_rework"]}

class ImprovementTests(unittest.TestCase):
    def test_strict_schema(self):
        for key, value in [("schema", True), ("patterns", ["unknown"]), ("task_id", "../x")]:
            r = run()
            r[key] = value
            with self.assertRaises(i.Invalid):
                i.validate_run(r)
        r = run()
        r["metrics"]["input_tokens"] = True
        with self.assertRaises(i.Invalid):
            i.validate_run(r)

    def test_unknown_and_privacy(self):
        r = run()
        i.validate_run(r)
        r["raw_log"] = "not allowed"
        with self.assertRaises(i.Invalid):
            i.validate_run(r)

    def test_record_idempotent_and_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"store.json"
            self.assertTrue(i.record(p, run()))
            self.assertFalse(i.record(p, run()))
            r = run()
            r["patterns"] = []
            with self.assertRaises(i.Invalid):
                i.record(p, r)
            self.assertEqual(len(i.load_store(p)["runs"]), 1)

    def test_repeated_distinct_tasks(self):
        self.assertEqual(i.analyze([run(), run(run_id="r2")]), [])
        self.assertEqual(i.analyze([run(), run("t2", run_id="r2")])[0]["distinct_tasks"], 2)

    def test_compare_and_missing(self):
        records = [run(t, rev, t+rev[0]) for t in ("t1","t2") for rev in (A,B)]
        for r in records:
            r["metrics"]["elapsed_seconds"] = 20 if r["harness_revision"] == A else 15
        result = i.compare(records,A,B,"fixture-model-v1")
        self.assertEqual(result["status"], "ready_for_human_review")
        self.assertEqual(result["metrics"]["elapsed_seconds"]["median_candidate_minus_baseline"], -5)
        self.assertIsNone(result["metrics"]["input_tokens"]["median_candidate_minus_baseline"])
        self.assertFalse(result["automatic_promotion"])

    def test_quality_blocks_and_unknown(self):
        records = [run(), run(revision=B,run_id="r2")]
        records[1]["quality"]["required_gates_passed"] = False
        self.assertEqual(i.compare(records,A,B,"fixture-model-v1")["status"], "quality_blocked")
        records[1]["quality"]["required_gates_passed"] = None
        self.assertEqual(i.compare(records,A,B,"fixture-model-v1")["status"], "insufficient_evidence")

    def test_ambiguous_pairs(self):
        with self.assertRaises(i.Invalid):
            i.compare([run(),run(run_id="r2")],A,B,"fixture-model-v1")

    def test_no_store_in_checkout(self):
        with self.assertRaises(i.Invalid):
            i.outside_git(Path(__file__).resolve().parent / "private.json")

if __name__ == "__main__":
    unittest.main()
