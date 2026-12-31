from typing import TypedDict


class Finding(TypedDict):
    id: str
    impact: str
    repair: str


class AgentState(TypedDict):
    goal: str
    original_html: str
    scan_results: dict
    violations: list[dict]
    plan: str
    audit_summary: str
    findings: list[Finding]
    repaired_html: str | None
    verification_results: dict | None
    retry_count: int
    max_retries: int
    candidate: str | None
    attempts: list[dict]
    logs: list[str]
    error: str | None
