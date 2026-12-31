from langgraph.graph import END, START, StateGraph

from agents.audit import audit
from agents.orchestrator import orchestrator
from agents.repair import repair
from agents.verification import verify
from state import AgentState


def validate(state: AgentState) -> dict:
    scan = state["scan_results"]
    if not isinstance(state["goal"], str) or not state["goal"].strip():
        return {"error": "Provide a non-empty goal."}
    if not isinstance(state["original_html"], str) or not state["original_html"].strip():
        return {"error": "Provide the original HTML."}
    if isinstance(scan, dict) and "violations" not in scan and "issues" in scan:
        try:
            scan = group_issues(scan)
        except ValueError:
            return {"error": "Invalid scanner issues or inconsistent report counts."}
    if not isinstance(scan, dict) or not isinstance(scan.get("violations"), list):
        return {"error": "Expected an axe results object with a violations list."}

    seen = set()
    for rule in scan["violations"]:
        if not isinstance(rule, dict):
            return {"error": "Expected a violation object."}
        name = rule.get("id")
        if not isinstance(name, str) or not name.strip() or name in seen:
            return {"error": "Each violation needs a unique non-empty id."}
        seen.add(name)
        nodes = rule.get("nodes")
        if not isinstance(nodes, list) or not nodes or not all(isinstance(n, dict) for n in nodes):
            return {"error": "Each violation needs a non-empty list of node objects."}
        for field in ("description", "help", "impact"):
            if rule.get(field) is not None and not isinstance(rule[field], str):
                return {"error": f"Invalid violation field {field}."}
    return {"violations": scan["violations"]}


def group_issues(report: dict) -> dict:
    """Convert Member 2's per-element report to one entry per axe rule."""
    issues = report["issues"]
    if not isinstance(issues, list):
        raise ValueError("Expected a list")
    grouped = {}
    for issue in issues:
        if not isinstance(issue, dict) or not isinstance(issue.get("id"), str):
            raise ValueError("Missing rule ID")
        if not isinstance(issue.get("target"), list) or not issue["target"]:
            raise ValueError("Missing node target")
        if not isinstance(issue.get("html"), str):
            raise ValueError("Missing node HTML")
        rule_id = issue["id"]
        metadata = {key: issue.get(key) for key in ("impact", "description", "help")}
        rule = grouped.setdefault(rule_id, {"id": rule_id, **metadata, "nodes": []})
        if any(rule[key] != value for key, value in metadata.items()):
            raise ValueError("Conflicting rule metadata")
        rule["nodes"].append(issue)
    for key, count in (("total_issues", len(issues)), ("rules_failed", len(grouped))):
        if key in report and report[key] != count:
            raise ValueError("Inconsistent count")
    return {"violations": list(grouped.values())}


def after_validation(state: AgentState) -> str:
    return END if state["error"] else "orchestrator"


def after_plan(state: AgentState) -> str:
    return END if state["error"] else "audit"


builder = StateGraph(AgentState)
builder.add_node("validate", validate)
builder.add_node("orchestrator", orchestrator)
builder.add_node("audit", audit)
builder.add_edge(START, "validate")
builder.add_conditional_edges("validate", after_validation, ["orchestrator", END])
builder.add_conditional_edges("orchestrator", after_plan, ["audit", END])
builder.add_edge("audit", END)
workflow = builder.compile()


def initial_state(goal: str, original_html: str, scan_results: dict) -> AgentState:
    return AgentState(
        goal=goal, original_html=original_html, scan_results=scan_results,
        violations=[], plan="", audit_summary="", findings=[],
        repaired_html=None, verification_results=None, retry_count=0,
        logs=[], error=None, attempts=[], max_retries=2, candidate=None,
    )


def run_workflow(goal: str, original_html: str, scan_results: dict) -> AgentState:
    """Run one audit with fresh state. Check error before displaying findings."""
    return workflow.invoke(initial_state(goal, original_html, scan_results))


def after_repair(state: AgentState) -> str:
    return END if state["error"] else "verify"


def after_verification(state: AgentState) -> str:
    if state["error"] or state["retry_count"] >= state["max_retries"]:
        return END
    return "repair" if state["attempts"][-1]["after"] else END


def run_repair(audit_result: AgentState, scanner, max_retries: int = 2) -> AgentState:
    """Continue a successful audit using the same scanner for each candidate."""
    if type(max_retries) is not int or not 0 <= max_retries <= 2:
        raise ValueError("max_retries must be 0, 1 or 2")
    if audit_result["error"]:
        return audit_result
    if not audit_result["violations"]:
        return {**audit_result, "logs": audit_result["logs"] + ["No repairs needed"]}

    loop = StateGraph(AgentState)
    loop.add_node("repair", repair)
    loop.add_node("verify", lambda state: verify(state, scanner, validate))
    loop.add_edge(START, "repair")
    loop.add_conditional_edges("repair", after_repair, ["verify", END])
    loop.add_conditional_edges("verify", after_verification, ["repair", END])
    return loop.compile().invoke({**audit_result, "max_retries": max_retries,
                                  "attempts": [], "retry_count": 0,
                                  "repaired_html": None, "verification_results": None})


def run_full_workflow(goal: str, html: str, scanner, max_retries: int = 2) -> AgentState:
    """Scan, audit, repair and re-scan a static page."""
    try:
        report = scanner(html)
    except Exception:
        failed = initial_state(goal, html, {})
        return {**failed, "error": "Initial scan failed. Check Chromium and axe-core.",
                "logs": ["Initial scan failed"]}
    result = run_workflow(goal, html, report)
    result["logs"].insert(0, "Initial scan completed")
    return run_repair(result, scanner, max_retries)
