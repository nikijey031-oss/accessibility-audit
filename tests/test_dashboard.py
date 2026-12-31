import json
import sys
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
from access_scan import validate_html, fetch, DEMO
from access_results import compare, activity, downloads, analyze

def report(*rules):
    return {"violations":[{"id":key,"nodes":[{"target":["button"]}]} for key in rules]}

snap = {"html":"<button></button>", "axe":report("button-name"),"time":"UTC","source":"Demo"}


class UnitTests(unittest.TestCase):
    def test_input(self):
        self.assertIn("Field Notes",validate_html(DEMO.read_bytes()))
        for data, name in [(b" ","a.html"),(b"<b>","a.txt"),(b"plain","a.htm"),(b"x"*2000001,"b.html")]:
            with self.assertRaises(ValueError):
                validate_html(data,name)

    def test_url(self):
        for value in ["","https://localhost","file:///etc/hosts","http://example.com",
                      "https://example.com@localhost/","https://bad.org:123"]:
            with self.assertRaises(ValueError):
                fetch(value,True)
        with self.assertRaises(ValueError):
            fetch("https://example.com",False)

    @patch.dict("os.environ",ACCESSAI_HOSTS="approved.test")
    @patch("socket.getaddrinfo")
    @patch("urllib3.HTTPSConnectionPool")
    def test_private_and_redirect(self,pool,dns):
        for ip in ["127.0.0.1","10.0.0.1","169.254.169.254","::1","224.0.0.1"]:
            dns.return_value=[(0,0,0,0,(ip,443))]
            with self.assertRaises(ValueError):
                fetch("https://approved.test",True)
        pool.assert_not_called()
        dns.return_value=[(0,0,0,0,("93.184.216.34",443))]
        get=pool.return_value.__enter__.return_value.urlopen
        get.return_value.status=302
        with self.assertRaises(ValueError):
            fetch("https://approved.test",True)
        self.assertFalse(get.call_args.kwargs["redirect"])
        self.assertEqual(pool.call_args.args[0],"93.184.216.34")
        get.return_value.status=200
        get.return_value.headers={"Content-Type":"text/html"}
        get.return_value.read.return_value=b"<p>hello</p>"
        self.assertEqual(fetch("https://approved.test",True),"<p>hello</p>")

    def test_unavailable(self):
        with patch.dict(sys.modules,workflow=None):
            self.assertIn("unavailable",analyze(snap)["error"])

    def test_api_error(self):
        for mock in [Mock(side_effect=RuntimeError("secret")),Mock(return_value={"error":"secret"})]:
            with patch.dict(sys.modules,workflow=SimpleNamespace(run_workflow=mock)):
                result=analyze(snap)
                self.assertIn("error",result)
                self.assertNotIn("secret",str(result))

    def test_contract(self):
        data={"plan":"Check","logs":[{"agent":"Audit Agent","status":"failed","timestamp":"12:02"}]}
        mock=Mock(return_value=data)
        with patch.dict(sys.modules,workflow=SimpleNamespace(run_workflow=mock)):
            states,logs=activity(analyze(snap))
            mock.assert_called_once_with("Improve website accessibility",snap["html"],snap["axe"])
            self.assertEqual(states["Audit"],"failed")
            self.assertEqual(logs,data["logs"])

    def test_pending(self):
        for value in [None,{},{"violations":[{}]},{"error":"bad","violations":[]}]:
            self.assertIsNone(compare(report("x"),value))
        self.assertIn("Verification pending",downloads(snap)["summary.txt"])

    def test_comparison(self):
        self.assertEqual(compare(report("a","b"),report("c")),dict(original=2,remaining=1,
            resolved=["a","b"],introduced=["c"],reduction=50))
        self.assertIsNone(compare(report(),report())["reduction"])

    def test_files(self):
        files=downloads({**snap,"ai":{"verification_results":report(),"repaired_html":"<p>ok</p>"}})
        self.assertEqual(json.loads(files["audit.json"])["comparison"]["reduction"],100)
        self.assertIn("button-name",files["summary.txt"])
        self.assertEqual(files["repaired.html"],"<p>ok</p>")
        self.assertNotIn("repaired.html",downloads(snap))
