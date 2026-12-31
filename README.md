# Accessibility Audit

Accessibility Audit finds accessibility issues in a web page, explains how they affect users, and proposes HTML and CSS repairs. It runs the same axe-core scanner before and after each repair so you can see which issues were resolved, which remain, and whether the change introduced new ones.

Built for the **Multi-Agent Orchestration** track of the Zyrelyx Global AI Hackathon. The app uses Python, Streamlit, Playwright, axe-core, LangGraph, and the Gemini API.

## Run locally

Extract the ZIP or clone the repository, then open the folder containing `app.py`. On Windows, double-click `Start-AccessAI.cmd` to set up the environment and launch the dashboard. For manual setup, use Python 3.12 and run the following in PowerShell. If you already have a working `venv`, skip the first command.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m playwright install chromium
.\venv\Scripts\python.exe -m streamlit run app.py
```

On Linux, use `python3 -m venv venv` and `./venv/bin/python`. Install Chromium and its system dependencies with `./venv/bin/python -m playwright install --with-deps chromium`. The Python dependencies include axe-core.

Open the local address printed by Streamlit. Select **Try a sample** to scan the included ShopEasy page immediately. Scanning works without a Gemini API key.

## Enable AI review and repair

Create a private `.env` beside `app.py`. This command preserves any existing configuration.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

In `.env`, set `GEMINI_API_KEY` to your own key and `GEMINI_MODEL` to a model available to your account. The example uses `gemini-3.5-flash-lite`. Restart Streamlit after changing these settings. For GitHub, include `.env.example` and keep `.env` private.

## Use the dashboard

1. **Scan a page.** Choose **Upload HTML** for a UTF-8 HTML file up to 2 MB, or **Website URL** for an approved HTTPS page. Select **Scan page**. Each finding includes the rule, severity, and affected elements.
2. **Run AI review.** Gemini receives the goal and rule metadata. The Orchestrator creates a plan, then the Audit Agent explains user impact and suggests repairs for the reported rules.
3. **Repair and verify.** This action sends the snapshot HTML and findings to Gemini. Use pages you have permission to share. The Repair Agent proposes a document with HTML and embedded CSS changes. The Verification Agent rescans it with axe-core. Choose zero to two additional repair attempts.
4. **Review the result.** Overview shows **Issues before repair** and **Issues after verification**. Each issue counts one element failing one rule. An after count of **Pending** means a verified result is not yet available. Expand **HTML changes** or **Agent execution log** for details.
5. **Export.** **Downloads** provides the full audit (`audit.json`), a text summary (`summary.txt`), and the original-format scanner report. After a repair candidate has been scanned, you can also download `repaired.html`. Reports can contain page content.

**Agent activity** shows the plan and returned execution history. **Comparison** shows rule counts, resolved and introduced rule IDs, and a source diff. One element can fail several rules, so the number of affected entries can exceed the number of failed rules.

## Enable website URL input

Before launching Streamlit, set `ACCESSAI_HOSTS` to the exact hostnames you are authorized to audit. For example, replace the placeholder below with your hostname.

```powershell
$env:ACCESSAI_HOSTS = "www.example.org"
```

The user must confirm permission in the dashboard. The fetcher accepts direct HTTPS pages on approved public IPv4 hosts and rejects redirects, credentials, query strings, and fragments. If a page cannot be fetched, upload its HTML instead.

## How the agents work together

```mermaid
flowchart LR
    Input[HTML or approved URL] --> Scan[Playwright and axe-core]
    Scan --> Plan[Orchestrator]
    Plan --> Audit[Audit Agent]
    Audit -->|User selects repair| Repair[Repair Agent]
    Repair --> Verify[Verification Agent]
    Verify -->|Issues remain and retries available| Repair
    Verify -->|Finished| Report[Results and downloads]
```

`app.py` runs the dashboard. `access_scan.py` creates the static snapshot and raw axe report. `access_results.py` connects the dashboard to the workflow and prepares comparisons and downloads. `workflow.py` defines the LangGraph routes, and `state.py` holds the shared plan, findings, candidates, verification results, and logs. The four agent implementations live in `agents/`.

An empty scan skips repair. A candidate with zero reported violations ends the repair loop. If issues remain when retries run out, the app returns the scanned candidate with the fewest newly introduced rules, breaking ties by affected node count. Review it before use because even the best candidate may leave issues unresolved or introduce a regression.

## Tests

Run from the project root after installing Chromium.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe -m pip check
```

The suite covers invalid inputs, API failures, retry limits, report downloads, and the integrated workflow. Browser tests use real Chromium and axe-core. Gemini responses in the automated tests are mocked, so the suite uses no API quota. For an optional live Gemini connection check, run `.\venv\Scripts\python.exe test_setup.py`.

## Scope and deployment

The scanner evaluates a normalized static snapshot at 1280 × 900. Page scripts, frames, and external resources are blocked. Inline styles are retained. Dynamic interactions and external styles can change accessibility on the live site. A zero count means axe reported no violations for that snapshot. Human review is still needed for keyboard behavior, meaningful labels, and WCAG conformance.

For deployment, install the Python dependencies and Playwright's Chromium system dependencies during the build. Start Streamlit on the hosting platform's assigned port. Configure `GEMINI_API_KEY`, `GEMINI_MODEL`, and any approved hosts on the server. For public access, isolate browser workers, restrict network egress, and limit access to quota-consuming AI actions.

## Team and AI assistance

Member 1 developed the Gemini agents, shared state, LangGraph workflow, retries, and backend tests. Member 2 developed the Streamlit dashboard, scanner, and reporting interface. Both members worked on integration and verification. OpenAI Codex assisted with implementation, debugging, testing, and documentation.
