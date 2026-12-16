#!/usr/bin/env python3
"""Snapshot ChainSafe Lodestar Hoodi beacon nodes via Grafana Prometheus (read-only).

Usage: hoodi_fork_snapshot.py [--json]   (needs GRAFANA_TOKEN/GRAFANA_URL in env)
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request

GENESIS = 1742213400
FORK_EPOCH = 143616

def q(expr):
    url = os.environ["GRAFANA_URL"] + "/api/datasources/proxy/1/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["GRAFANA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    out = {}
    for s in d["data"]["result"]:
        out[s["metric"].get("instance")] = (s["metric"], float(s["value"][1]))
    return out

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sel = '{network="hoodi",job="beacon"}'
    head = q(f"beacon_head_slot{sel}")
    sync = q(f"lodestar_sync_status{sel}")
    peers = q(f"libp2p_peers{sel}")
    fin = q(f"beacon_finalized_epoch{sel}")
    up = q(f"time() - process_start_time_seconds{sel}")
    ver = q(f"lodestar_version{sel}")
    now = time.time()
    clock = int((now - GENESIS) // 12)
    rows = []
    insts = set(head) | set(ver) | set(up)
    for i in sorted(insts):
        m = (ver.get(i) or head.get(i) or up.get(i))[0]
        rows.append({
            "instance": i, "group": m.get("group"), "version": (ver.get(i, ({}, 0))[0]).get("version"),
            "head": int(head[i][1]) if i in head else None,
            "lag": clock - int(head[i][1]) if i in head else None,
            "sync": int(sync[i][1]) if i in sync else None,
            "peers": int(peers[i][1]) if i in peers else None,
            "fin": int(fin[i][1]) if i in fin else None,
            "uptime_h": round(up[i][1] / 3600, 1) if i in up else None,
        })
    if a.json:
        print(json.dumps({"ts": int(now), "clock_slot": clock, "clock_epoch": clock // 32, "rows": rows}, indent=1))
        return
    print(f"clock slot {clock} epoch {clock//32} (fork epoch {FORK_EPOCH}, {FORK_EPOCH*32 - clock} slots to go)")
    for r in sorted(rows, key=lambda r: (r["group"] or "", r["instance"])):
        print(f'{r["group"]:<11} {r["instance"]:<40} {str(r["version"])[:28]:<28} lag={r["lag"]} sync={r["sync"]} peers={r["peers"]} fin={r["fin"]} up={r["uptime_h"]}h')

if __name__ == "__main__":
    main()
