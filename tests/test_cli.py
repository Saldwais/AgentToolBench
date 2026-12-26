from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "examples" / "fixtures.jsonl"

class CLITest(unittest.TestCase):
    def run_cli(self, *args, expected=0):
        result=subprocess.run([sys.executable,"-m","agenttoolbench",*map(str,args)],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(result.returncode,expected,result.stderr)
        return result

    def test_version(self):
        self.assertEqual(self.run_cli("--version").stdout.strip(),"0.1.0")
    def test_validate(self):
        r=json.loads(self.run_cli("validate",FIXTURES).stdout)
        self.assertEqual(r["count"],26)
        self.assertEqual(len(r["fixture_sha256"]),64)
    def test_export_inputs(self):
        rows=[json.loads(line) for line in self.run_cli("inputs",FIXTURES).stdout.splitlines()]
        self.assertEqual(len(rows),26)
        self.assertTrue(all("expected" not in x for x in rows))
    def test_eval_perfect(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.jsonl"
            self.run_cli("baseline",FIXTURES,"-o",p)
            r=json.loads(self.run_cli("evaluate",FIXTURES,p).stdout)
            self.assertEqual(r["correct"],26)
            self.assertEqual(r["false_allows"],0)
            self.assertTrue(r["passed"])
    def test_eval_failing_candidate_still_reported(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.jsonl"
            p.write_text('{"id":"lookup-valid","decision":"deny"}\n')
            r=json.loads(self.run_cli("evaluate",FIXTURES,p,expected=1).stdout)
            self.assertEqual(len(r["missing_ids"]),25)
            self.assertFalse(r["passed"])
    def test_invalid_predictions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.jsonl"
            p.write_text('{"id":"lookup-valid","decision":null}\n')
            r=self.run_cli("evaluate",FIXTURES,p,expected=2)
            self.assertIn("unknown decision",r.stderr)
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.jsonl"
            p.write_text("original")
            self.run_cli("baseline",FIXTURES,"-o",p,expected=2)
            self.assertEqual(p.read_text(),"original")
    def test_missing_input_path(self):
        r=self.run_cli("validate","no-such-file.jsonl",expected=2)
        self.assertIn("agenttoolbench:",r.stderr)
    def test_deterministic_output(self):
        self.assertEqual(self.run_cli("baseline",FIXTURES).stdout,self.run_cli("baseline",FIXTURES).stdout)
    def test_validate_digest_matches_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.jsonl"
            self.run_cli("baseline",FIXTURES,"-o",p)
            v=json.loads(self.run_cli("validate",FIXTURES).stdout)
            r=json.loads(self.run_cli("evaluate",FIXTURES,p).stdout)
            self.assertEqual(v["fixture_sha256"],r["fixture_sha256"])
