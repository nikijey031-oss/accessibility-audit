"""Run the real graph with local browser scans and controlled model replies."""
import json
import unittest
from unittest.mock import patch
from access_scan import scan
from access_results import analyze, repair_review, compare, downloads

class Integration(unittest.TestCase):
    def test_audit_rescan_and_download(self):
        html = '<!doctype html><html lang="en"><head><title>Shop</title></head><body><main><h1>Products</h1><button></button></main></body></html>'
        run = scan("HTML upload", html)
        self.assertEqual([r["id"] for r in run["axe"]["violations"]],["button-name"])
        fixed = run["html"].replace("<button>", "<button>Buy")
        with patch("agents.orchestrator.generate",return_value="Inspect button"), \
             patch("agents.audit.generate",return_value=json.dumps({"findings":[dict(id="button-name",impact="Unnamed control",repair="Add label")]})), \
             patch("agents.repair.generate",return_value=json.dumps({"html":fixed})):
            audit = analyze(run)
            self.assertFalse(audit.get("error"),audit.get("error"))
            result = repair_review(audit)
        self.assertFalse(result["error"])
        self.assertEqual(result["verification_results"]["after"],0)
        self.assertEqual(compare(run["axe"],result["verification_results"])["resolved"],["button-name"])
        self.assertEqual(downloads(dict(run,ai=result,time="test",source="HTML upload"))["repaired.html"],fixed)
