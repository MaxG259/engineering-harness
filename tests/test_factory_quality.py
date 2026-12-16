import importlib.util
import pathlib
import unittest
from contextlib import redirect_stdout
import io
spec = importlib.util.spec_from_file_location("harness_factory", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "harness.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

class FactoryTests(unittest.TestCase):
    def test_performance(self):
        cfg = {"metrics": [{"id": "latency", "direction": "lower", "max_regression_pct": 10}]}
        old = {"environment": "ci", "workload": "smoke", "values": {"latency": 100}}
        with redirect_stdout(io.StringIO()):
            self.assertEqual(h.performance_check(cfg, old, dict(old, values={"latency": 105})), 0)
            self.assertEqual(h.performance_check(cfg, old, dict(old, values={"latency": 120})), 1)
            with self.assertRaises(h.Invalid):
                h.performance_check(cfg, old, dict(old, environment="other"))
    def test_higher_is_better(self):
        cfg = {"metrics": [{"id": "rate", "direction": "higher", "max_regression_pct": 5}]}
        old = {"environment": "ci", "workload": "smoke", "values": {"rate": 100}}
        with redirect_stdout(io.StringIO()):
            self.assertEqual(h.performance_check(cfg, old, dict(old, values={"rate": 90})), 1)
            self.assertEqual(h.performance_check(cfg, old, dict(old, values={"rate": 110})), 0)
