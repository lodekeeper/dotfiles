#!/usr/bin/env python3
"""Check sampled log-source coverage in a saved Grafana/Loki metric envelope.

Usage: python3 scripts/debug/check-loki-coverage.py --input saved.json --expect expected.json
Expected manifest: {"start": 3600, "end": 7200, "step": 3600,
                    "streams": [{"instance": "node-a", "unit": "beacon.service"}]}
Input: {"params": {"query": "...", "start": ..., "end": ..., "step": ...},
        "response": {"status": "success", "data": {"resultType": "matrix", "result": [...]}}}

Discover actual stream labels before selecting the query. Native logs observed in
this stack use job=systemd plus unit=beacon.service/validator.service, not the
Docker-style job=beacon/validator. Build expectations from independent deployment
evidence, not returned series; do not assume every beacon has a validator.
Use unfiltered log counts aggregated by exactly the inventory's identity labels.
For nonoverlapping hourly count_over_time(...[1h]) windows, request evaluations
from intended_window_start+3600 through intended_window_end, step=3600.

The helper validates supplied metric samples, not LogQL semantics, lookback,
freshness, collection completeness, continuous availability or node health.
Positive bins do not establish absence of errors or untruncated error searches.
No network access or file writes. Exit 0=covered, 1=incomplete, 2=unknown/invalid.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{name} must be an integer number of seconds")
    number = float(value)
    if not math.isfinite(number) or not number.is_integer():
        raise ValueError(f"{name} must be an integer number of seconds")
    return int(number)


def labels(value: object) -> dict[str, str]:
    if not isinstance(value, dict) or not value:
        raise ValueError("stream labels must be a nonempty object")
    if any(not isinstance(k, str) or not k or not isinstance(v, str) or not v for k, v in value.items()):
        raise ValueError("stream label names and values must be nonempty strings")
    return value


def check(envelope: object, expected: object) -> dict:
    if not isinstance(envelope, dict) or not isinstance(expected, dict):
        raise ValueError("input and expectations must be objects")
    start, end, step = (integer(expected.get(k), k) for k in ("start", "end", "step"))
    if start < 0 or end < start or step <= 0 or (end - start) % step:
        raise ValueError("expected grid must be nonnegative, ordered and step-aligned")
    bins = (end - start) // step + 1
    if bins > 10000:
        raise ValueError("expected grid exceeds 10000 bins")
    streams = expected.get("streams")
    if not isinstance(streams, list) or not 1 <= len(streams) <= 1000:
        raise ValueError("expected streams must contain 1..1000 label objects")
    identities = [labels(s) for s in streams]
    keys = set(identities[0])
    if any(set(s) != keys for s in identities):
        raise ValueError("all expected streams must use the same identity label keys")
    ids = [tuple(sorted(s.items())) for s in identities]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate expected stream identity")
    params = envelope.get("params")
    if not isinstance(params, dict) or not isinstance(params.get("query"), str) or not params["query"].strip():
        raise ValueError("input needs saved params including query/start/end/step")
    for name, value in zip(("start", "end", "step"), (start, end, step)):
        if integer(params.get(name), f"params.{name}") != value:
            raise ValueError(f"params.{name} differs from intended grid")
    response = envelope.get("response")
    if not isinstance(response, dict) or response.get("status") != "success":
        raise ValueError("Loki response is not successful")
    # Loki warnings can indicate partial results; never silently certify them.
    if response.get("warnings") or envelope.get("warnings"):
        raise ValueError("response contains warnings; coverage is unknown")
    data = response.get("data")
    if not isinstance(data, dict) or data.get("resultType") != "matrix" or not isinstance(data.get("result"), list):
        raise ValueError("Loki data must contain a matrix result list")
    grid = set(range(start, end + 1, step))
    found = {}
    unmatched = 0
    for series in data["result"]:
        if not isinstance(series, dict):
            raise ValueError("matrix series must be an object")
        metric = labels(series.get("metric"))
        identity = tuple(sorted((k, metric[k]) for k in keys if k in metric))
        samples = series.get("values")
        if not isinstance(samples, list):
            raise ValueError("matrix series values must be a list")
        positive, seen = set(), set()
        for sample in samples:
            if not isinstance(sample, list) or len(sample) != 2:
                raise ValueError("matrix sample must be [timestamp, count]")
            timestamp = integer(sample[0], "sample timestamp")
            if timestamp not in grid or timestamp in seen:
                raise ValueError("duplicate or off-grid sample timestamp")
            seen.add(timestamp)
            if isinstance(sample[1], bool) or not isinstance(sample[1], (str, int, float)):
                raise ValueError("sample count must be numeric")
            count = float(sample[1])
            if not math.isfinite(count) or count < 0:
                raise ValueError("sample count must be finite and nonnegative")
            if count > 0:
                positive.add(timestamp)
        if identity not in ids:
            unmatched += 1
            continue
        if identity in found:
            raise ValueError("duplicate expected identity; aggregate by inventory labels first")
        found[identity] = positive
    results = []
    for identity, label_set in zip(ids, identities):
        positive = found.get(identity, set())
        results.append({"labels": label_set, "status": "missing" if identity not in found else
                        "covered" if len(positive) == bins else "partial",
                        "positiveBins": len(positive), "expectedBins": bins,
                        "uncoveredTimestamps": sorted(grid - positive)})
    covered = sum(r["status"] == "covered" for r in results)
    return {"verdict": "covered" if covered == len(results) else "incomplete",
            "scope": "positive supplied metric bins only; not node health or absence of errors",
            "start": start, "end": end, "step": step, "query": params["query"],
            "coveredStreams": covered, "expectedStreams": len(results),
            "unmatchedSeries": unmatched, "streams": results}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--expect", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = check(json.loads(args.input.read_text()), json.loads(args.expect.read_text()))
    except (OSError, UnicodeError, ValueError, OverflowError) as exc:
        print(json.dumps({"verdict": "unknown", "error": str(exc)}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["verdict"] == "covered" else 1


if __name__ == "__main__":
    raise SystemExit(main())
