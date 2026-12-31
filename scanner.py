"""Original Member 2 interface plus a full snapshot for the LangGraph handoff."""
from pathlib import Path
import json
from access_scan import scan, validate_html

BASE_DIR = Path(__file__).resolve().parent
SAMPLE = BASE_DIR / "samples" / "test.html"


def summarize(results):
    issues = []
    for violation in results["violations"]:
        for node in violation["nodes"]:
            issues.append({
                "id": violation["id"],
                "impact": violation.get("impact"),
                "description": violation["description"],
                "help": violation["help"],
                "html": node["html"],
                "target": node["target"],
                "help_url": violation["helpUrl"]
            })
    return {
        "total_issues": len(issues),
        "rules_failed": len(results["violations"]),
        "rules_passed": len(results["passes"]),
        "issues": issues
    }


def scan_html(html):
    return summarize(scan("HTML upload", html)["axe"])


if __name__ == "__main__":
    report = scan_html(SAMPLE.read_text(encoding="utf-8"))
    data = json.dumps(report, indent=4)
    print(data)
    (BASE_DIR / "report.json").write_text(data, encoding="utf-8")
