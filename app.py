"""Streamlit UI. Only fixed application styling is rendered as HTML."""
import difflib

from collections import Counter
import streamlit as st
from scanner import scan, validate_html, SAMPLE, BASE_DIR, summarize
from charts import overview
import json

from access_results import analyze, repair_review, compare, activity, downloads, now

st.set_page_config(page_title="Accessibility Audit", page_icon="🔎", layout="wide")
css = (BASE_DIR / "assets" / "style.css").read_text(encoding="utf8")
st.markdown(f"<style>{css}</style>",unsafe_allow_html=True)


try:
    from workflow import run_workflow, run_repair
    ready = True
except ImportError:
    ready = False
run = st.session_state.get("audit_run")
with st.sidebar:
    st.caption("Autonomous AI Accessibility Auditor")
    st.divider()
    view = st.radio("Workspace", ["Overview","Agent activity","Comparison","Downloads"])
    st.divider()
    st.caption("Scanner · Playwright + axe-core")
    st.caption("Workflow loaded · Gemini key checked on use" if ready else "Scanner only · Backend unavailable")
    if run and st.button("Clear audit"):
        del st.session_state["audit_run"]
        st.rerun()

st.title("Accessibility Audit" if view == "Overview" else view)

def show_counts(rows, verified):
    before, after = st.columns(2)
    before.metric("Issues before repair", sum(len(rule["nodes"]) for rule in rows))
    after.metric("Issues after verification", verified["after"] if verified else "Pending")
    st.caption("Each issue is one affected element for one axe rule.")


def show_changes(run, result):
    with st.expander("HTML changes"):
        diff = difflib.unified_diff(run["html"].splitlines(), result["repaired_html"].splitlines(),
                                    fromfile="Original", tofile="Repaired", lineterm="")
        st.code("\n".join(diff), language="diff")
    with st.expander("Agent execution log"):
        for event in result.get("logs", []):
            st.text(event)


if view == "Overview" and run and (run.get("ai") or {}).get("verification_results"):
    result = run["ai"]
    st.subheader("Repair results")
    show_counts(run["axe"]["violations"], result["verification_results"])
    show_changes(run, result)

if view == "Overview":
    panel = st.expander("Scan another page") if run else st.container(border=True)
    with panel:
        method = st.radio("Scan a page", ["Upload HTML", "Website URL"], horizontal=True,
                          key="scan_method")
        value, authorized = "", False
        if method == "Website URL":
            source = "URL"
            value = st.text_input("Approved HTTPS page", placeholder="https://example.org/shop")
            authorized = st.checkbox("I have permission to audit this site.")
            can_scan = bool(value.strip() and authorized)
        else:
            source = "HTML upload"
            upload = st.file_uploader("HTML file (UTF-8, up to 2 MB)", type=["html", "htm"])
            can_scan = upload is not None
        st.caption("Scan page runs axe-core locally on a static snapshot. Page scripts and external resources are blocked.")
        submit = st.button("Scan page", type="primary", disabled=not can_scan)
        sample = st.button("Try a sample", type="tertiary")
        if submit or sample:
            try:
                if sample:
                    source, value = "ShopEasy", SAMPLE.read_text(encoding="utf8")
                elif source == "HTML upload":
                    value = validate_html(upload.getvalue(), upload.name)
                with st.spinner("Scanning the page with axe-core…"):
                    snapshot = scan(source, value, authorized)
                st.session_state["audit_run"] = {"source": source, "time": now(), **snapshot}
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
                if run:
                    st.warning("The previous scan is still displayed.")
if not run:
    if view != "Overview":
        st.info("Scan a page in Overview to see results here.")
    st.stop()

report = run["axe"]
rows = report["violations"]
ai = run.get("ai",{})
st.caption(f"Latest scan · {run['source']} · {run['time']} · axe-core {report['testEngine']['version']}")
if ai.get("error"):
    st.warning(ai["error"])
if view in ("Overview","Agent activity"):
    if ready and ("ai" not in run or ai.get("error")):
        st.caption("AI review sends the goal and rule metadata to Gemini. Repair is a separate step. Gemini quota may apply.")
        if st.button("Run AI review"):
            with st.spinner("Waiting for workflow results…"):
                run["ai"] = analyze(run)
                run["audit_time"] = now()
                run.pop("repair_time",None)
            st.rerun()
    elif ready and ai.get("violations") and "repair_time" not in run:
        st.info("Repair sends the page HTML and findings to Gemini. Use only authorized, non-sensitive pages.")
        retries = st.selectbox("Maximum additional repair attempts", [0,1,2],index=2)
        if st.button("Repair and verify",type="primary"):
            with st.spinner("Generating a candidate and running fresh axe-core scans…"):
                run["ai"] = repair_review(ai,retries)
                run["repair_time"] = now()
            st.rerun()
    elif ai.get("verification_results"):
        best = ai["verification_results"]
        st.caption("Open Downloads for the repaired HTML and audit report.")
        if best["new"] or best["after"] >= best["before"]:
            st.warning("New rules or no net improvement. Review this candidate before use.")
    elif not ready and "ai" not in run:
        st.info("Scanner only · Add Member 1’s workflow.py to enable AI review.")

if view == "Overview":
    st.subheader("Original scan findings")
    levels = ["critical","serious","moderate","minor"]
    counts = Counter(v.get("impact") for v in rows)
    cards = st.columns(5)
    cards[0].metric("Violated rules",len(rows))
    for column,level in zip(cards[1:],levels):
        column.metric(level.title(),counts[level])
    total = sum(len(v["nodes"]) for v in rows)
    st.write(f"**{total} affected node entries** · One element may fail several rules.")
    unknown = len(rows)-sum(counts[x] for x in levels)
    if unknown:
        st.write(f"{unknown} rules have no standard severity.")
    overview(report)
    if rows:
        with st.expander("Severity by rule"):
            for level in levels:
                st.progress(counts[level]/len(rows), text=f"{level.title()} · {counts[level]} of {len(rows)}")
    else:
        st.success("No violations reported for this snapshot.")
    st.caption(f"{len(report.get('incomplete',[]))} incomplete checks. Automated checks cannot establish WCAG compliance.")
    if ai.get("audit_summary"):
        st.text(str(ai["audit_summary"]))
    findings = {f.get("id"):f for f in ai.get("findings") or [] if isinstance(f,dict)}
    if rows:
        st.subheader("Findings")
        selected = st.selectbox("Filter by severity",["All",*levels])
    for v in rows:
        if selected != "All" and selected != v.get("impact"):
            continue
        with st.expander(f"{v['id']} · {v.get('impact')} · {len(v['nodes'])} node entries"):
            st.text(v.get("help",""))
            st.text(v.get("description",""))
            refs = [t for t in v.get("tags",[]) if t.startswith("wcag")]
            st.text("WCAG tags · "+(", ".join(refs) or "None supplied"))
            if v.get("helpUrl","").startswith("https://dequeuniversity.com/"):
                st.link_button("View recommended solution",v["helpUrl"],key="help-"+v["id"])
            else:
                st.text(v.get("helpUrl",""))
            finding = findings.get(v["id"],{})
            st.write("**User impact**")
            st.text(str(finding.get("impact") or "No AI explanation available."))
            st.write("**Suggested repair**")
            st.text(str(finding.get("repair") or "See the scanner guidance below."))
            for n in v["nodes"]:
                st.code(str(n["target"]),language="text")
                st.code(n["html"],language="html")
                st.text(n.get("failureSummary",""))
elif view == "Agent activity":
    st.text(f"{run['time']} · Browser scan and axe-core evaluation completed")
    for field,title in [("audit_time","AI review"),("repair_time","Repair workflow")]:
        if field in run:
            st.text(f"{run[field]} · {title} returned")
    states, logs = activity(ai)
    st.caption("Returned workflow history · Status updates appear after the backend returns.")
    for agent, status in states.items():
        with st.container(border=True):
            st.write(f"**{agent} Agent**")
            st.text(status)
    if "retry_count" in ai:
        st.text(f"Retries reported · {ai['retry_count']}")
    if ai.get("plan"):
        st.subheader("Execution plan")
        st.text(str(ai["plan"]))
    if logs:
        st.json(logs)
    else:
        st.info("No workflow events received.")
elif view == "Comparison":
    delta = compare(report,ai.get("verification_results"))
    st.subheader("Accessibility issue counts")
    show_counts(rows, ai.get("verification_results") if delta is not None else None)
    if delta is None:
        st.info("No repairs needed for this scan." if ai.get("audit_summary") and not rows else "To get the after count, open Overview, complete AI review, then select Repair and verify.")
    else:
        best = ai["verification_results"]
        for number,attempt in enumerate(ai.get("attempts",[]),1):
            st.text(f"Attempt {number} · {attempt['after']} node entries · {len(attempt['new'])} new rules")
        if best["new"] or best["after"] >= best["before"]:
            st.warning("Review for regressions. A scanned candidate may still be worse than the original.")
        cols = st.columns(3)
        cols[0].metric("Original rules",delta["original"])
        cols[1].metric("Remaining rules",delta["remaining"])
        cols[2].metric("Net reduction",str(delta["reduction"])+"%" if delta["reduction"] is not None else "N/A")
        for key in ("resolved","introduced"):
            st.text(f"{key.title()} rules ({len(delta[key])}) · "+(", ".join(delta[key]) or "None"))
        st.caption("Based on backend verification rule IDs. Changes to individual nodes within the same rule are not counted.")
    fixed = ai.get("repaired_html")
    with st.expander("Snapshot source"):
        st.code(run["html"],language="html")
    if isinstance(fixed,str) and fixed.strip():
        with st.expander("Proposed HTML and changes"):
            st.code(fixed,language="html")
            st.code("\n".join(difflib.unified_diff(run["html"].splitlines(),fixed.splitlines(),lineterm="")),language="diff")
else:
    st.write("Reports include page content. Review any proposed HTML before opening it in a browser.")
    st.download_button("Download original-format report",json.dumps(summarize(report),indent=2),
                       file_name="accessibility_report.json",mime="application/json")
    for name,data in downloads(run).items():
        mime = {"json":"application/json","txt":"text/plain","html":"application/octet-stream"}[name.split(".")[-1]]
        st.download_button("Download "+name,data.encode(),file_name=name,mime=mime)
