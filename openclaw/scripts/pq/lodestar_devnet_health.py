#!/usr/bin/env python3
"""Fast Lodestar health check on active PQ-family devnets (orb/pq/izar/heze/hegota), read-only.

Prints ONE JSON object: {"fire": bool, "message": str, "state": {...}}.
Fires only when a new problem key appears (or on first failure to check), so a healthy or
unchanged devnet stays quiet. Keys: <net>:node-down:<host>, <net>:node-behind:<host>,
<net>:missed:<host>, <net>:finality, <net>:check-error.

Usage: lodestar_devnet_health.py [--prev-hex HEX] [--dry-run]
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

FAMILY_RE = re.compile(r"^(orb|pq|izar|heze|hegota)-devnet", re.I)
BEHIND_SLOTS = 4
MISSED_WINDOW = 64  # slots
MISSED_PER_HOST = 2
FINALITY_LAG_EPOCHS = 4
UA = {"User-Agent": "lodekeeper-devnet-health"}


def get(url, timeout=6):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


def active_devnets():
    p = subprocess.run(["panda", "devnets"], capture_output=True, text=True, timeout=20)
    nets = []
    for line in p.stdout.splitlines()[1:]:
        cols = line.split()
        if len(cols) >= 3 and cols[2] == "active" and FAMILY_RE.match(cols[0]):
            nets.append(cols[0])
    return nets


def check(net):
    base = f"https://dora.{net}.ethpandaops.io/api/v1"
    issues, summary = {}, {}
    d = get(f"{base}/clients/consensus")
    c = d.get("data", d)
    c = c.get("clients", c) if isinstance(c, dict) else c
    heads = [x.get("head_slot") or 0 for x in c]
    net_head = max(heads) if heads else 0
    lod = [x for x in c if (x.get("client_name") or "").startswith("lodestar") or (x.get("version") or "").startswith("Lodestar")]
    summary["lodestar_nodes"] = len(lod)
    if not lod:
        return issues, summary  # Lodestar not on this devnet
    for x in lod:
        host = x.get("client_name") or x.get("peer_id", "?")[:12]
        if x.get("status") != "online":
            issues[f"{net}:node-down:{host}"] = f"{net}: {host} status={x.get('status')} ({(x.get('version') or '')[:30]})"
        elif net_head - (x.get("head_slot") or 0) > BEHIND_SLOTS:
            issues[f"{net}:node-behind:{host}"] = f"{net}: {host} head {x.get('head_slot')} vs network {net_head} ({net_head - (x.get('head_slot') or 0)} slots behind, peers {x.get('peer_count')})"
    summary["versions"] = sorted({(x.get("version") or "")[:32] for x in lod})
    s = get(f"{base}/slots?limit={MISSED_WINDOW}&with_missing=1")["data"]
    s = s["slots"] if isinstance(s, dict) else s
    missed = {}
    for x in s:
        name = x.get("proposer_name") or ""
        if name.startswith("lodestar") and x.get("status") == "Missing":
            missed.setdefault(name, []).append(x["slot"])
    for host, slots in missed.items():
        if len(slots) >= MISSED_PER_HOST:
            issues[f"{net}:missed:{host}"] = f"{net}: {host} missed {len(slots)} proposals in the last {MISSED_WINDOW} slots ({sorted(slots)[-4:]})"
    e = get(f"{base}/epochs?limit=8")["data"]
    e = e["epochs"] if isinstance(e, dict) and "epochs" in e else e
    cur = max(x.get("epoch", 0) for x in e) if e else 0
    fin = [x.get("epoch", 0) for x in e if x.get("finalized")]
    if e and (not fin or cur - max(fin) >= FINALITY_LAG_EPOCHS):
        issues[f"{net}:finality"] = f"{net}: not finalizing (current epoch {cur}, last finalized {max(fin) if fin else 'none in last 8'})"
    summary["head"] = net_head
    return issues, summary


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--prev-hex", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    prev = {}
    if a.prev_hex:
        try:
            prev = json.loads(bytes.fromhex(a.prev_hex).decode("utf-16-be"))
        except Exception:  # noqa: BLE001
            prev = {}
    issues, summaries = {}, {}
    try:
        nets = active_devnets()
    except Exception as ex:  # noqa: BLE001
        nets = []
        issues["panda:check-error"] = f"panda devnets failed: {ex}"
    for net in nets:
        try:
            i, s = check(net)
            issues.update(i)
            summaries[net] = s
        except Exception as ex:  # noqa: BLE001
            issues[f"{net}:check-error"] = f"{net}: Dora check failed: {str(ex)[:120]}"
    prev_keys = set(prev.get("active", []))
    new = {k: v for k, v in issues.items() if k not in prev_keys}
    # A single failed HTTP check is noise: only fire on check errors seen twice in a row
    errs_prev = set(prev.get("errs", []))
    fire_keys = [k for k in new if not k.endswith("check-error") or k in errs_prev]
    lines = []
    if fire_keys:
        lines.append("NEW Lodestar devnet problems:")
        lines += [f"- {issues[k]}" for k in sorted(fire_keys)]
        others = [issues[k] for k in sorted(issues) if k not in fire_keys]
        if others:
            lines.append("Still open:")
            lines += [f"- {v}" for v in others]
    cleared = sorted(prev_keys - set(issues))
    lines.append(
        f"Checked {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}: "
        + "; ".join(f"{n} lodestar={s.get('lodestar_nodes')} head={s.get('head')} {','.join(s.get('versions', []))}" for n, s in summaries.items())
        + (f"; cleared: {', '.join(cleared)}" if cleared else "")
    )
    state = {
        "active": sorted(k for k in issues if not k.endswith("check-error") or k in errs_prev),
        "errs": sorted(k for k in issues if k.endswith("check-error")),
    }
    out = {"fire": bool(fire_keys), "message": "\n".join(lines), "state": state}
    print(json.dumps(out, indent=2 if a.dry_run else None))


if __name__ == "__main__":
    sys.exit(main())
