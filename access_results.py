"""Day 1 contract adapter and report calculations."""
import copy
import json
import os
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def redact(value):
    text = json.dumps(value, default=str, ensure_ascii=False)
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        if os.getenv(name):
            text = text.replace(json.dumps(os.environ[name], ensure_ascii=False)[1:-1], "[redacted]")
    return json.loads(text)


def analyze(snapshot):
    try:
        from workflow import run_workflow
    except Exception:
        return {"error":"Scanner only · Backend unavailable. Check workflow.py and its dependencies."}
    try:
        result = run_workflow("Improve website accessibility", snapshot["html"],
                              copy.deepcopy(snapshot["axe"]))
        if not isinstance(result, dict) or not result:
            raise ValueError()
        if result.get("error") and not result.get("logs"):
            return {"error":"Backend reported a failure. Check the model and API configuration."}
        return redact(result)
    except Exception:
        return {"error":"Backend request failed. Check dependencies, credentials and quota."}


def repair_review(audit, retries=2):
    from access_scan import scan
    from workflow import run_repair

    def rescan(candidate):
        return scan("HTML upload", candidate)["axe"]

    try:
        return redact(run_repair(copy.deepcopy(audit), rescan, max_retries=retries))
    except Exception:
        return {**audit,"error":"Repair failed. Check browser and workflow dependencies.",
                "logs":audit.get("logs",[]) + ["Repair request failed"]}


def compare(before, after):
    if not isinstance(after,dict) or after.get("error") or not isinstance(after.get("violations"),list):
        return None
    def ids(scan):
        return {v["id"] for v in scan["violations"] if isinstance(v,dict)
                and isinstance(v.get("id"),str) and v["id"].strip()}
    a, b = ids(before), ids(after)
    if len(b) != len(after["violations"]):
        return None
    return dict(original=len(a), remaining=len(b), resolved=sorted(a-b),
                introduced=sorted(b-a), reduction=round(100*(len(a)-len(b))/len(a),1) if a else None)


def activity(ai):
    logs = ai.get("logs") or ai.get("execution_logs") or ai.get("agent_logs") or []
    if not isinstance(logs,list):
        logs = [logs]
    events = {}
    for row in logs:
        if isinstance(row,str):
            if row.startswith("Orchestrator "):
                events["orchestrator"] = "Failed" if "failed" in row else "Plan generated"
            elif row.startswith("Audit "):
                events["audit"] = "Failed" if "failed" in row else "Completed"
            elif row.startswith("Repair "):
                events["repair"] = "Attempt started" if "attempt" in row else "Failed or rejected"
            elif row.startswith("Verification "):
                events["repair"] = "Candidate generated"
                events["verification"] = "Failed" if "failed" in row else "Scan completed"
        if isinstance(row,dict) and row.get("status"):
            key = str(row.get("agent") or row.get("node","")).lower().replace("_","").replace(" ","")
            events[key.removesuffix("agent")] = str(row["status"])
    evidence = {"Orchestrator":ai.get("plan"), "Audit":ai.get("audit_summary") or ai.get("findings"),
                "Repair":ai.get("repaired_html"), "Verification":ai.get("verification_results")}
    return {k:events.get(k.lower(),"Output received" if v else "No event reported")
            for k,v in evidence.items()}, logs


def downloads(run):
    scan, ai = run["axe"],run.get("ai",{})
    change = compare(scan,ai.get("verification_results"))
    rows = scan["violations"]
    lines = ["Accessibility Audit",run["time"],run["source"],
             f"{len(rows)} violated rules, {sum(len(v['nodes']) for v in rows)} affected node entries",
             "Automated checks cover a subset of accessibility requirements.",
             ai.get("error") or ai.get("audit_summary") or "Scanner results",
             json.dumps(change) if change else "Verification pending"]
    for v in rows:
        lines.append(f"\n{v['id']} ({v.get('impact')})  {v.get('help','')}")
        for n in v["nodes"]:
            lines.append(f"{n.get('target')}  {n.get('failureSummary','')}")
    for f in ai.get("findings") or []:
        if isinstance(f,dict):
            lines.append(f"{f.get('id')}  {f.get('impact')}  Suggested repair: {f.get('repair')}")
    files = {"audit.json":json.dumps(redact({**run,"comparison":change}),indent=2,ensure_ascii=False),
             "summary.txt":"\n".join(map(str,redact(lines)))}
    if isinstance(ai.get("repaired_html"),str) and ai["repaired_html"].strip():
        files["repaired.html"] = ai["repaired_html"]
    return files
