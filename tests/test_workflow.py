import io
import json
import os
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from main import main
from workflow import run_workflow, run_repair, run_full_workflow


RULE = {"id": "button-name", "nodes": [{"target": ["#cart"]}]}
FINDING = {"id": "button-name", "impact": "Unnamed control", "repair": "Add visible text"}
REPORT = json.dumps({"findings": [FINDING]})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        for mock in (
            patch.dict(os.environ, {"GEMINI_API_KEY": "fake", "GEMINI_MODEL": "test"}),
            patch("config.load_dotenv"),
            patch("config.genai.Client"),
        ):
            self.addCleanup(mock.stop)
            result = mock.start()
        self.request = result.return_value.__enter__.return_value.models.generate_content
        self.request.side_effect = [SimpleNamespace(text="Audit first"), SimpleNamespace(text=REPORT)]

    def run_scan(self, scan):
        return run_workflow("Check controls", "<button></button>", scan)

    def test_success(self):
        output = self.run_scan({"violations": [RULE]})
        self.assertIsNone(output["error"])
        self.assertEqual(output["findings"], [FINDING])
        self.assertEqual(output["violations"], [RULE])
        self.assertEqual(output["logs"], ["Orchestrator created plan", "Audit completed"])
        self.assertIsNone(output["repaired_html"])
        self.assertIsNone(output["verification_results"])
        prompt = self.request.call_args.kwargs["contents"]
        self.assertIn("Audit first", prompt)
        self.assertNotIn("#cart", prompt)

    def test_cli_sample(self):
        output = io.StringIO()
        with patch("sys.argv", ["main.py"]), redirect_stdout(output):
            self.assertEqual(main(), 0)
        self.assertIn("SIMULATED SAMPLE", output.getvalue())
        self.assertIn("button-name", output.getvalue())

    def test_empty_scan(self):
        output = self.run_scan({"violations": []})
        self.assertIn("zero violations", output["audit_summary"])
        self.assertEqual(output["findings"], [])
        self.request.assert_called_once()

    def test_complete_repair(self):
        html = "<html><body><button></button></body></html>"
        fixed = html.replace("<button>", "<button>Buy")
        self.request.side_effect = [
            SimpleNamespace(text="Plan"), SimpleNamespace(text=REPORT),
            SimpleNamespace(text=json.dumps({"html": fixed})),
        ]
        def scanner(page):
            return {"violations": [] if page == fixed else [RULE]}

        output = run_full_workflow("Fix", html, scanner)
        self.assertIsNone(output["error"])
        self.assertEqual(output["repaired_html"], fixed)
        self.assertEqual(output["verification_results"]["resolved"], ["button-name"])
        self.assertEqual(output["retry_count"], 0)

    @patch("agents.repair.generate")
    def test_retry_limit_keeps_best(self, generate):
        audit = self.run_scan({"violations": [RULE]})
        first = "<html><button>Buy</button></html>"
        generate.side_effect = [json.dumps({"html": first.replace("Buy", label)})
                                for label in ("Buy", "Pay", "Order")]
        def scanner(page):
            if page == first:
                return {"violations": [RULE]}
            return {"violations": [dict(RULE, id="color-contrast")]}

        output = run_repair(audit, scanner)
        self.assertEqual(output["retry_count"], 2)
        self.assertEqual(generate.call_count, 3)
        self.assertEqual(output["repaired_html"], first)
        self.assertEqual(output["attempts"][-1]["new"], ["color-contrast"])

    @patch("agents.repair.generate", return_value='{"html":"<html></html>"}')
    def test_reject_deleted_control(self, generate):
        audit = self.run_scan({"violations": [RULE]})
        output = run_repair(audit, lambda page: {"violations": []})
        self.assertIn("rejected", output["error"])
        self.assertIsNone(output["repaired_html"])

    @patch("agents.repair.generate", return_value='{"html":"<html><button>Buy</button></html>"}')
    def test_invalid_verification(self, generate):
        audit = self.run_scan({"violations": [RULE]})
        output = run_repair(audit, lambda page: {})
        self.assertIn("Verification failed", output["error"])
        self.assertIsNone(output["verification_results"])
        self.assertIsNone(output["repaired_html"])

    def test_scanner_report(self):
        issue = {"id": "button-name", "target": ["#cart"], "html": "<button></button>"}
        scan = {"issues": [issue, dict(issue, target=["#buy"])], "rules_failed": 1}
        output = self.run_scan(scan)
        self.assertIsNone(output["error"])
        self.assertEqual(output["violations"][0]["nodes"], scan["issues"])
        self.assertEqual(output["findings"], [FINDING])
        self.assertEqual(output["scan_results"], scan)

    def test_invalid_scanner_report(self):
        for scan in ({"issues": [None]}, {"issues": [], "total_issues": 1}):
            self.assertTrue(self.run_scan(scan)["error"])
        self.request.assert_not_called()

    def test_bad_input(self):
        for scan in (None, {}, {"violations": "bad"}, {"violations": [RULE, RULE]},
                     {"violations": [None]}, {"violations": [{"id": "x", "nodes": []}]}):
            with self.subTest(scan=scan):
                self.assertTrue(self.run_scan(scan)["error"])
        self.request.assert_not_called()

    def test_missing_configuration(self):
        for name in ("GEMINI_MODEL", "GEMINI_API_KEY"):
            with patch.dict(os.environ, {name: ""}):
                self.assertIn(name, self.run_scan({"violations": [RULE]})["error"])
        self.request.assert_not_called()

    @patch("config.time.sleep")
    def test_temporary_audit_failure(self, sleep):
        error = RuntimeError("private details")
        error.code = 503
        self.request.side_effect = [SimpleNamespace(text="Plan"), error, SimpleNamespace(text=REPORT)]
        output = self.run_scan({"violations": [RULE]})
        self.assertIsNone(output["error"])
        self.assertEqual(output["plan"], "Plan")
        self.assertEqual(output["findings"], [FINDING])
        self.assertEqual(self.request.call_args_list[1], self.request.call_args_list[2])
        sleep.assert_called_once_with(2)

    @patch("config.time.sleep")
    def test_retry_limit(self, sleep):
        error = RuntimeError("private details")
        error.code = 503
        self.request.side_effect = error
        output = self.run_scan({"violations": [RULE]})
        self.assertIn("503", output["error"])
        self.assertNotIn("private", output["error"])
        self.assertEqual(self.request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_provider_error(self):
        self.request.side_effect = RuntimeError("private details")
        output = self.run_scan({"violations": [RULE]})
        self.assertIn("request failed", output["error"])
        self.assertNotIn("private", output["error"])
        self.request.assert_called_once()

    def test_empty_plan(self):
        self.request.side_effect = [SimpleNamespace(text="  ")]
        self.assertIn("empty", self.run_scan({"violations": [RULE]})["error"])
        self.request.assert_called_once()

    def test_invalid_audit(self):
        for findings in ([], [FINDING, FINDING], [dict(FINDING, id="invented")],
                         [dict(FINDING, repair=" ")]):
            with self.subTest(findings=findings):
                self.request.side_effect = [
                    SimpleNamespace(text="Plan"),
                    SimpleNamespace(text=json.dumps({"findings": findings})),
                ]
                output = self.run_scan({"violations": [RULE]})
                self.assertTrue(output["error"])
                self.assertEqual(output["findings"], [])
                self.assertEqual(output["plan"], "Plan")
