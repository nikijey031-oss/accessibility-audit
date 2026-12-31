from state import AgentState


def counts(violations):
    return {item["id"]: len(item["nodes"]) for item in violations}


def verify(state: AgentState, scanner, validate) -> dict:
    logs = state["logs"]
    try:
        report = scanner(state["candidate"])
        checked = validate({**state, "scan_results": report})
        if checked.get("error"):
            raise ValueError("Invalid verification scan")
        violations = checked["violations"]
    except Exception:
        return {"candidate": None, "error": "Verification failed. Check Chromium and axe-core.",
                "logs": logs + ["Verification scan failed"]}

    original = counts(state["violations"])
    current = counts(violations)
    summary = {
        "before": sum(original.values()), "after": sum(current.values()),
        "resolved": sorted(original.keys() - current.keys()),
        "remaining": sorted(original.keys() & current.keys()),
        "new": sorted(current.keys() - original.keys()),
        "counts_before": original, "counts_after": current,
    }
    attempts = state["attempts"] + [summary]
    update = {"attempts": attempts, "candidate": None}
    previous = state["verification_results"]
    # Rank by new rules first, then by total affected node entries.
    score = (len(summary["new"]), summary["after"])
    if previous is None or score < (len(previous["new"]), previous["after"]):
        update["repaired_html"] = state["candidate"]
        update["verification_results"] = {**summary, "report": report, "violations": violations}
    logs = logs + [f"Verification {len(attempts)}: {summary['after']} node entries, "
                   f"{len(summary['new'])} new rules"]
    if not current:
        logs.append("No violations reported by axe-core on this scan")
    elif state["retry_count"] >= state["max_retries"]:
        logs.append("Retry limit reached. Review the best scanned candidate.")
    else:
        logs.append("Retrying unresolved issues")
    return {**update, "logs": logs}
