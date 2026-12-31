import argparse
import json
from pathlib import Path

from workflow import run_workflow


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze supplied axe-core results.")
    parser.add_argument("--html", type=Path)
    parser.add_argument("--scan", type=Path)
    parser.add_argument("--goal", default="Improve website accessibility")
    args = parser.parse_args()
    if bool(args.html) != bool(args.scan):
        parser.error("Provide both --html and --scan.")
    if not args.html:
        print("SIMULATED SAMPLE — no website was scanned.")
        samples = Path(__file__).parent / "samples"
        args.html = samples / "sample.html"
        args.scan = samples / "axe.json"
    try:
        html = args.html.read_text(encoding="utf-8-sig")
        scan = json.loads(args.scan.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        parser.error("Check the file paths, UTF-8 encoding and JSON syntax.")
    result = run_workflow(args.goal, html, scan)
    if result["error"]:
        print(result["error"])
        return 1
    print(result["plan"])
    print(result["audit_summary"])
    for finding in result["findings"]:
        print(f"\n{finding['id']}\nImpact: {finding['impact']}\nRepair: {finding['repair']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
