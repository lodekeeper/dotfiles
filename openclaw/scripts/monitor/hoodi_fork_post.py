#!/usr/bin/env python3
"""Fleet-wide Gloas health summary for ChainSafe Hoodi beacon nodes over a window (read-only).

Usage: hoodi_fork_post.py [--window 10m]   (needs GRAFANA_TOKEN/GRAFANA_URL)
"""
import argparse, json, os, urllib.parse, urllib.request

def q(expr):
    url = os.environ["GRAFANA_URL"] + "/api/datasources/proxy/1/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["GRAFANA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]["result"]

def per_inst(expr):
    return {s["metric"].get("instance", "?"): float(s["value"][1]) for s in q(expr)}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window", default="10m")
    w = ap.parse_args().window
    S = '{network="hoodi",job="beacon"}'
    checks = {
        "envelopes processed": f"increase(beacon_block_payload_envelope_processing_seconds_count{S}[{w}])",
        "envelope avg s": f"increase(beacon_block_payload_envelope_processing_seconds_sum{S}[{w}]) / increase(beacon_block_payload_envelope_processing_seconds_count{S}[{w}])",
        "envelope queue dropped": f"increase(lodestar_payload_envelope_processor_queue_dropped_jobs_total{S}[{w}])",
        "payload errors": f"sum by (instance)(increase(beacon_block_payload_errors_total{S}[{w}]))",
        "reorgs": f"increase(beacon_reorgs_total{S}[{w}])",
        "epoch transition max-bucket p99 s": f"histogram_quantile(0.99, sum by (instance, le)(increase(lodestar_stfn_epoch_transition_seconds_bucket{S}[{w}])))",
        "become head avg s": f"increase(lodestar_gossip_block_elapsed_time_till_become_head_seconds_sum{S}[{w}]) / increase(lodestar_gossip_block_elapsed_time_till_become_head_seconds_count{S}[{w}])",
        "process block p99 s": f"histogram_quantile(0.99, sum by (instance, le)(increase(lodestar_stfn_process_block_seconds_bucket{S}[{w}])))",
    }
    for name, expr in checks.items():
        try:
            v = per_inst(expr)
        except Exception as e:
            print(f"{name}: query failed {e!r}"); continue
        vals = sorted(((k, x) for k, x in v.items() if x == x), key=lambda t: -t[1])
        if not vals:
            print(f"{name}: no data"); continue
        tot = sum(x for _, x in vals)
        print(f"{name}: n={len(vals)} max={vals[0][1]:.3f} ({vals[0][0]}) min={vals[-1][1]:.3f} ({vals[-1][0]}) sum={tot:.2f}")
    print("notify_new_payload results:")
    for s in q(f"sum by (result)(increase(lodestar_execution_engine_notify_new_payload_result_total{S}[{w}]))"):
        print("  ", s["metric"], round(float(s["value"][1]), 1))

if __name__ == "__main__":
    main()
