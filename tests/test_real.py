"""Real Chromium and axe-core checks. No model calls."""
import unittest
from access_scan import scan

class BrowserTests(unittest.TestCase):
    def test_demo(self):
        result = scan("Demo")
        ids = {v["id"] for v in result["axe"]["violations"]}
        self.assertTrue({"button-name","image-alt","label","color-contrast"} <= ids)
        self.assertIn("Field Notes",result["html"])

    def test_clean_and_inert(self):
        html = """<!doctype html><html lang="en"><head><title>Home</title></head>
        <body onload="document.body.remove()"><main><h1>Welcome</h1>
        <script>document.body.remove()</script><iframe src="https://example.invalid"></iframe>
        </main></body></html>"""
        result = scan("HTML upload",html)
        self.assertEqual(result["axe"]["violations"],[])
        self.assertIn("Welcome",result["html"])
        for part in ["onload","<script","iframe"]:
            self.assertNotIn(part,result["html"])

    def test_shopeasy_adapter(self):
        from scanner import scan_html, SAMPLE
        report = scan_html(SAMPLE.read_text(encoding="utf8"))
        self.assertEqual(report["total_issues"],len(report["issues"]))
        self.assertEqual(report["rules_failed"],len({i["id"] for i in report["issues"]}))
        self.assertGreater(report["rules_passed"],0)
        self.assertTrue(any(i["id"]=="image-alt" for i in report["issues"]))
        self.assertIn("help_url",report["issues"][0])
