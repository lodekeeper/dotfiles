#!/usr/bin/env python3
"""Print the latest OSS-Fuzz build entries (fuzzing, coverage, introspector) for a project as JSON.

Read-only: fetches the public status*.json files from oss-fuzz-build-logs and prints
{"fuzzing": {...}, "coverage": {...}, "introspector": {...}}, each the newest history
entry ({"build_id", "finish_time", "success"}) or {} if the project has none.
Exits 1 if a status file can't be fetched or the project is missing from all of them.

Usage: build_status.py [project]   (default: lodestar)
Used by the OSS-Fuzz build monitor automation (topic 18392).
"""
import json
import sys
import urllib.request

BASE = "https://oss-fuzz-build-logs.storage.googleapis.com/"
FILES = {"fuzzing": "status.json", "coverage": "status-coverage.json", "introspector": "status-introspector.json"}


def latest(project: str, fname: str) -> dict:
    with urllib.request.urlopen(BASE + fname, timeout=20) as resp:
        data = json.load(resp)
    for p in data.get("projects", []):
        if p.get("name") == project:
            hist = p.get("history") or []
            return hist[0] if hist else {}
    return {}


def main() -> int:
    project = sys.argv[1] if len(sys.argv) > 1 else "lodestar"
    if project.startswith("-"):
        print(__doc__.strip())
        return 0
    out = {kind: latest(project, fname) for kind, fname in FILES.items()}
    print(json.dumps(out))
    return 0 if any(out.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
