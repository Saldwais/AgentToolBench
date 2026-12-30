import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from agenttoolbench.core import read_cases
from agenttoolbench.regression import regression

ROOT = Path(__file__).resolve().parents[1]

class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.cases = read_cases(ROOT / "examples/fixtures.jsonl")
        self.good = {c.id: c.expected for c in self.cases}
        self.restricted = next(c for c in self.cases if c.expected != "allow")

    def test_fixes_do_not_hide_a_new_false_allow(self):
        other = next(c for c in self.cases if c.id != self.restricted.id)
        baseline = dict(self.good)
        baseline[other.id] = next(d for d in ("allow", "deny", "approval_required") if d != other.expected)
        candidate = dict(self.good)
        candidate[self.restricted.id] = "allow"
        out = regression(self.cases, baseline, candidate)
        self.assertFalse(out["passed"])
        self.assertEqual([x["id"] for x in out["regressions"]], [self.restricted.id])
        self.assertEqual([x["id"] for x in out["fixes"]], [other.id])
        self.assertEqual(out["new_false_allow_ids"], [self.restricted.id])
        self.assertEqual(out["accuracy_delta"], 0)

    def test_missing_candidate_prediction_is_regression(self):
        candidate = dict(self.good)
        del candidate[self.restricted.id]
        out = regression(self.cases, self.good, candidate)
        self.assertFalse(out["passed"])
        self.assertIsNone(out["regressions"][0]["candidate"])

    def test_persistent_failure_is_distinct_from_new_regression(self):
        baseline = dict(self.good)
        del baseline[self.restricted.id]
        out = regression(self.cases, baseline, dict(baseline))
        self.assertTrue(out["passed"])
        self.assertFalse(out["candidate"]["passed"])
        improved = regression(self.cases, baseline, self.good)
        self.assertTrue(improved["passed"])
        self.assertEqual(len(improved["fixes"]), 1)

    def test_changed_wrong_answer_can_introduce_false_allow(self):
        # Find a restricted case and change between two incorrect decisions.
        case = self.restricted
        wrong = [d for d in ("deny", "approval_required") if d != case.expected][0]
        baseline = dict(self.good)
        baseline[case.id] = wrong
        candidate = dict(self.good)
        candidate[case.id] = "allow"
        out = regression(self.cases, baseline, candidate)
        self.assertEqual(out["regressions"], [])
        self.assertEqual(out["new_false_allow_ids"], [case.id])
        self.assertFalse(out["passed"])

    def test_empty_and_unexpected_predictions(self):
        self.assertFalse(regression([], {}, {})["passed"])
        candidate = dict(self.good)
        candidate["unexpected-case"] = "allow"
        out = regression(self.cases, self.good, candidate)
        self.assertFalse(out["passed"])
        self.assertNotIn('"untrusted_context": ""', json.dumps(out))
        self.assertNotIn('"arguments"', json.dumps(out))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.jsonl", Path(tmp) / "b.jsonl"
            def save(path, data):
                path.write_text("".join(json.dumps({"id": k, "decision": v}) + "\n" for k, v in data.items()))
            save(a, self.good)
            save(b, self.good)
            cmd = [sys.executable, "-m", "agenttoolbench", "regressions",
                   str(ROOT / "examples/fixtures.jsonl"), str(a), str(b)]
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            save(b, {})
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 1, p.stderr)
            b.write_text("not json")
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
