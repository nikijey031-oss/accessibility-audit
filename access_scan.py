"""Static audit worker. Only the HTTPS client is allowed to fetch an external page."""
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from urllib.parse import urlsplit
import urllib3

LIMIT = 2_000_000
DEMO = Path(__file__).with_name("demo.html")


def validate_html(data, name="page.html"):
    if not name.lower().endswith((".html", ".htm")):
        raise ValueError("Select an HTML or HTM file.")
    if len(data) > LIMIT:
        raise ValueError("Choose a page smaller than 2 MB.")
    try:
        html = data.decode("utf-8-sig").strip()
    except UnicodeDecodeError:
        raise ValueError("Save the HTML as UTF-8 and try again.") from None
    if not html or "\x00" in html or not re.search(r"<[a-zA-Z][^>]*>", html):
        raise ValueError("Provide a nonempty HTML document with markup.")
    return html


def fetch(url, authorized):
    if not authorized:
        raise ValueError("Confirm permission to scan this site.")
    try:
        u = urlsplit(url)
        host = u.hostname or ""
        valid = (u.scheme == "https" and u.netloc.lower() in (host, host+":443")
                 and re.fullmatch(r"[a-z0-9.-]+", host) and "." in host
                 and not u.query and not u.fragment and "\\" not in url
                 and not any(ord(c) <= 32 for c in url))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("Enter a direct HTTPS page without credentials, query or fragment.")
    allowed = {h.strip().lower() for h in os.getenv("ACCESSAI_HOSTS", "").split(",")}
    if host not in allowed:
        raise ValueError("Host not approved. Ask the operator to add its exact name to ACCESSAI_HOSTS.")
    try:
        ips = [ipaddress.ip_address(r[4][0]) for r in
               socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
        if not ips or any(not i.is_global or i.is_multicast
                          or i.is_reserved for i in ips if i.version == 4):
            raise ValueError("Non-public address blocked.")
        public = next((i for i in ips if i.version == 4), None)
        if public is None:
            raise ValueError("A public IPv4 address is required.")
        # Pin the TCP destination. TLS and the Host header use the approved name.
        with urllib3.HTTPSConnectionPool(str(public), port=443, server_hostname=host,
                assert_hostname=host, cert_reqs="CERT_REQUIRED",
                timeout=urllib3.Timeout(connect=4, read=7)) as pool:
            response = pool.urlopen("GET", u.path or "/", headers={"Host": host,
                "Accept-Encoding": "identity"}, retries=False, redirect=False,
                preload_content=False)
            try:
                if response.status != 200:
                    raise ValueError("Expected HTTP 200. Redirects are blocked. Use the final URL.")
                if response.headers.get("Content-Type","").split(";")[0].strip().lower() != "text/html":
                    raise ValueError("URL must return HTML.")
                if response.headers.get("Content-Encoding","identity").lower() != "identity":
                    raise ValueError("Compressed responses are unsupported. Upload the HTML.")
                return validate_html(response.read(LIMIT+1, decode_content=False))
            finally:
                response.close()
    except (OSError, urllib3.exceptions.HTTPError):
        raise ValueError("HTTPS failed. Check DNS, certificate and connection timeout.") from None


def render(html):
    from bs4 import BeautifulSoup
    from playwright.sync_api import sync_playwright
    from importlib.resources import files
    soup = BeautifulSoup(html, "html5lib")
    for tag in soup.select("script,iframe,frame,object,embed,base,link,meta[http-equiv]"):
        tag.decompose()
    for tag in soup.find_all(True):
        for key in list(tag.attrs):
            if key.startswith("on") or key == "srcdoc":
                del tag[key]
    axe = files("axe_playwright_python").joinpath("axe.min.js").read_text(encoding="utf8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("ACCESSAI_CHROMIUM") or None,
                    args=["--disable-background-networking","--host-resolver-rules=MAP * ~NOTFOUND"])
        try:
            ctx = browser.new_context(service_workers="block", offline=True,
                                      viewport={"width":1280,"height":900})
            page = ctx.new_page()
            def intercept(route):
                if route.request.url == "https://snapshot.invalid/" and route.request.is_navigation_request():
                    route.fulfill(body=str(soup), content_type="text/html; charset=utf-8",
                        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"})
                else:
                    route.abort()
            ctx.route("**/*", intercept)
            page.goto("https://snapshot.invalid/", timeout=8000)
            page.evaluate(axe + "\n;void 0")
            return page.evaluate("""async () => {
                const html = document.documentElement.outerHTML;
                const report = await axe.run(document, {iframes:false});
                if (document.documentElement.outerHTML !== html) throw Error("DOM changed");
                return {html, axe:report};
            }""")
        finally:
            browser.close()


def scan(source, value="", authorized=False):
    try:
        run = subprocess.run([sys.executable, str(Path(__file__).resolve())],
            input=json.dumps([source,value,authorized]), capture_output=True,
            encoding="utf8", timeout=35,
            env={k:v for k,v in os.environ.items() if k.upper() not in
                 {"GEMINI_API_KEY","GOOGLE_API_KEY"}})
    except subprocess.TimeoutExpired:
        raise ValueError("Scan timed out after 35 seconds. Try a smaller document.") from None
    if run.returncode:
        raise ValueError("Scanner stopped. Check the installed dependencies.")
    result = json.loads(run.stdout)
    if "error" in result:
        raise ValueError(result["error"])
    return result


if __name__ == "__main__":
    source, value, authorized = json.load(sys.stdin)
    try:
        html = (fetch(value, authorized) if source == "URL" else
                validate_html(DEMO.read_bytes() if source == "Demo" else value.encode()))
        output = render(html)
    except ValueError as exc:
        output = {"error":str(exc)}
    except Exception:
        output = {"error":"Browser scan failed. Install Playwright Chromium and check dependencies."}
    print(json.dumps(output))
