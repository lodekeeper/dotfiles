#!/usr/bin/env python3
"""Print the latest OSS-Fuzz coverage-build entry for a project as JSON (read-only).

Usage: coverage_status.py [project]   (default: lodestar)
Output: {"build_id": ..., "finish_time": ..., "success": bool} or {} if none.
"""
import json
import sys
import urllib.request

URL = "https://oss-fuzz-build-logs.storage.googleapis.com/status-coverage.json"


def main() -> int:
    project = sys.argv[1] if len(sys.argv) > 1 else "lodestar"
    if project.startswith("-"):
        print(__doc__.strip())
        return 0
    with urllib.request.urlopen(URL, timeout=20) as resp:
        data = json.load(resp)
    for p in data.get("projects", []):
        if p.get("name") == project:
            hist = p.get("history") or []
            print(json.dumps(hist[0] if hist else {}))
            return 0
    print(json.dumps({"error": f"project {project} not in status-coverage.json"}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
