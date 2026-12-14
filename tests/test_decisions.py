import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from harness import Invalid, validate


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(task_id="fixture", stage="implementation", revision="rev",
                         action="COMPLETE", reason="done", evidence=["local-ref"],
                         next_action="verification")

    def test_actions(self):
        for action in ("DRAFT", "ASK", "ESCALATE", "COMPLETE"):
            with self.subTest(action=action):
                validate("decision", dict(self.data, action=action))

    def test_invalid_values(self):
        for patch in ({"action": "UNKNOWN"}, {"action": []}, {"stage": "unknown"},
                      {"revision": " "}, {"evidence": []}, {"evidence": [42]},
                      {"evidence": "ref"}, {"extra": True}):
            with self.subTest(patch=patch), self.assertRaises(Invalid):
                validate("decision", dict(self.data, **patch))

    def test_missing_fields(self):
        for key in self.data:
            value = copy.deepcopy(self.data)
            del value[key]
            with self.subTest(key=key), self.assertRaises(Invalid):
                validate("decision", value)

    def test_question_without_evidence(self):
        validate("decision", dict(self.data, action="ASK", evidence=[]))
