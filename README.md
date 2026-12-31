# Accessibility Audit
Autonomous AI Accessibility Auditor | Streamlit dashboard for the Day 1 workflow contract

The Streamlit dashboard and Member 1's LangGraph workflow now run from one folder. No credentials or installed environments are included.

## Optional AI configuration

1. In the extracted folder next to app.py, copy .env.example to .env if no .env exists. In PowerShell use `if (!(Test-Path .env)) { Copy-Item .env.example .env }`.
2. Edit .env in VS Code. Supply your own private GEMINI_API_KEY and select a GEMINI_MODEL available to your project. Keep the key out of chat, Git and screenshots. Restart after changing settings.
3. Choose Upload HTML or Website URL and select Scan page, or select Try a sample for a local demonstration. Then select Run AI review. The first button uses a browser locally. AI review sends goal and rule metadata to Gemini. Repair and verify sends HTML and violation details to Gemini. Use only non-sensitive authorized pages. Each candidate gets a new local scan. Up to two additional attempts are allowed. Use zero retries to limit calls.
4. Review Agent activity, Comparison and Downloads. The report compares failed rule IDs and shows affected node counts. The best candidate is chosen among attempts by fewest new rules then fewest node entries. It can still have regressions. Review changes and any missing resources before opening or deploying a downloaded file.

## Start on Windows
Extract the entire ZIP first. Double-click Start-AccessAI.cmd to install dependencies and start the app from its own folder, or use the commands below. Do not run the app from inside the ZIP.
Open the extracted AccessAI directory in VS Code. Use Python 3.12. If you already have a working venv, skip the first line.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m playwright install chromium
.\venv\Scripts\python.exe -m streamlit run app.py
```

On Linux use python3 -m venv venv and venv/bin/python instead of the Windows executable. Install the browser and system packages with python -m playwright install --with-deps chromium. ACCESSAI_CHROMIUM can override the browser executable with an absolute path to a compatible Chromium.

Choose ShopEasy or Demo and Run accessibility scan. Inspect the four severity categories and open each finding. Check Agent activity, Comparison and Downloads in the sidebar. Count each violated rule once. Node entries can repeat across rules. An incomplete check needs review. A clean scan does not establish WCAG compliance.

## Implementation

app.py calls scanner.scan for the normalized snapshot and raw axe report. access_results.analyze passes them to workflow.run_workflow for validation, planning and audit. The next button calls workflow.run_repair with the saved state and the same scanner. An error or the retry cap ends the graph. Each scan replaces the previous session results. Activity shows returned logs and local completion times. No live token streaming.

Run python test_setup.py only for an optional paid live model check. main.py is a separate audit-only CLI with simulated default data. Use app.py for the complete workflow.

## URL policy and scope
Demo and uploads work without an approved site. URL mode defaults to deny. To enable, set the following in PowerShell before starting Streamlit, replacing the example with a host you control or have permission to test.

```powershell
$env:ACCESSAI_HOSTS="www.example.org,shop.example.org"
```

Only approve trusted exact public hosts. The user must also confirm permission. Direct HTTPS GET only, public IPv4 pinned after DNS lookup, TLS hostname verification, no redirects, credentials, query strings, fragments or nonstandard ports. No proxy or browser fetching. UTF-8 HTML up to 2 MB, identity encoding, overall worker timeout 35 seconds. Use the final URL or upload if unsupported.

The browser renders a normalized static snapshot at 1280 × 900. Page scripts, inline handlers, frames and external styles or resources are blocked or stripped. Inline CSS is retained. axe-core runs locally. The scanner checks DOM stability around the scan. Dynamic applications, external styles and interactions may yield different results on the live page. The source shown is the snapshot. Reports can contain sensitive markup.

## Tests and deployment
Run from the project root with the environment's Python.
```
python -m unittest discover -s tests -v
python -m pip check
```
test_app.py uses controlled workflow and network responses. test_real.py runs real Chromium and the axe-core script shipped with axe-playwright-python. No Gemini calls are needed.

Day 3 checklist
- Use a host with Playwright system dependencies and a browser installed at build time. Run Streamlit on the platform port behind authenticated HTTPS. Keep secrets server-side and outside git. Restrict who can trigger paid AI reviews.
- Before public deployment isolate workers using a non-root sandbox, deny internal and metadata network routes at the infrastructure layer, limit CPU, memory and concurrency, and configure backend API timeouts. Application filters alone are insufficient for hostile inputs. Keep URL mode off until approved hosts and egress restrictions are tested.
- Validate with the actual backend, a permitted HTTPS site, keyboard-only navigation, screen reader and mobile widths. Test the deployed build with an expired credential and no internet. Keep Demo available.
- Do not publish audit reports, credentials or third-party page data. Review generated patches and verify manually before merging.

## ShopEasy integration
The supplied ShopEasy page is the default fixture. The Field Notes fixture is labelled Demo. Run python scanner.py to regenerate report.json in the original format. Download the original-format report for compatibility or audit.json for the full snapshot. charts.py separates node severity from rule outcomes. Source changes clear stale findings. Sidebar navigation preserves the latest scan. After returning to Overview you may need to select the upload again to start another scan.

The original npm manifests are retained for reference. No npm install is needed because the Python package supplies axe-core. The archive intentionally omits installed modules, the old report and the local virtual environment. Create a fresh virtual environment. The flat project includes the original agents, state, configuration, tests and workflow.
