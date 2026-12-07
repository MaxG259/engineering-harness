import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("harness_flags", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "harness.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

class FlagsTests(unittest.TestCase):
    def test_defaults(self):
        self.assertTrue(h.resolve_flags({})["features"]["runtime"])
        self.assertFalse(h.resolve_flags({})["future"]["strict_handoff_v2"])

    def test_invalid(self):
        for config in ({"future": {"typo": True}}, {"features": {"runtime": 1}}, {"unknown": {}}, {"future": []}):
            with self.subTest(config=config), self.assertRaises(h.Invalid):
                h.resolve_flags(config)

    def test_override(self):
        self.assertFalse(h.resolve_flags({"features": {"runtime": False}})["features"]["runtime"])

    def test_handoff_preview(self):
        data = dict(task_id="T", sender="worker", receiver="lead", revision="R", summary="done", evidence=[], next_action="review", delivery="sent")
        h.validate("handoff", data)
        with self.assertRaises(h.Invalid):
            h.validate("handoff", data, True)
        data.update(delivery="acknowledged", evidence=[{"source": "test", "status": "PASS"}])
        h.validate("handoff", data, True)
        data["receiver"] = "worker"
        with self.assertRaises(h.Invalid):
            h.validate("handoff", data, True)
