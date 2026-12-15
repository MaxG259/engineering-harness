import importlib.util
import pathlib
import unittest
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("harness_loop", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "harness.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

class LoopTests(unittest.TestCase):
    def state(self, budget=2):
        return dict(task_id="T", route="small", history=[], completed=[
            dict(stage=s, actor="dev", revision="R", evidence="ref")
            for s in ("spec", "implementation")], loop=dict(budget=budget, failures=[], blocked=False))

    def result(self, state, result="FAIL"):
        h.loop_result(state, SimpleNamespace(result=result, actor="qa", revision="R", evidence="test", finding="F"))

    def test_default_off(self):
        self.assertFalse(h.resolve_flags({})["features"]["feedback_loop"])

    def test_retry_and_repeat(self):
        state = self.state()
        self.result(state)
        self.assertEqual(h.validate_state(state), "implementation")
        state["completed"].append(dict(stage="implementation", actor="dev", revision="R", evidence="ref"))
        self.result(state)
        self.assertTrue(state["loop"]["blocked"])

    def test_zero_budget(self):
        state = self.state(0)
        self.result(state)
        self.assertTrue(state["loop"]["blocked"])

    def test_pass(self):
        state = self.state()
        self.result(state, "PASS")
        self.assertEqual(h.validate_state(state), "finish")
