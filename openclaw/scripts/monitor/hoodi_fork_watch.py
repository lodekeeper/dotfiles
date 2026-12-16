#!/usr/bin/env python3
"""Watch ChainSafe Lodestar Hoodi beacon nodes across the Gloas fork (read-only).

Polls Grafana Prometheus + Loki every --interval seconds until --until (unix ts).
Exits 3 on the first anomaly (with a report), 0 at --until with a summary.
Usage: hoodi_fork_watch.py --until <unix_ts> [--interval 30] [--log FILE]
Needs GRAFANA_TOKEN / GRAFANA_URL in env.
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request, collections

GENESIS = 1742213400
FORK_EPOCH = 143616
NOISE = re.compile(r"QUEUE_ERROR_QUEUE_MAX_LENGTH|Route .* not found|\[rest\]")

def get(path, params):
    url = os.environ["GRAFANA_URL"] + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["GRAFANA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def prom(expr):
    d = get("/api/datasources/proxy/1/api/v1/query", {"query": expr})
    return {s["metric"].get("instance"): float(s["value"][1]) for s in d["data"]["result"]}

def loki_errors(start, end):
    d = get("/api/datasources/proxy/4/loki/api/v1/query_range", {
        "query": '{network="hoodi",job="beacon"} |~ "m(error|warn).\\\\[39m:"',
        "start": str(int(start)), "end": str(int(end)), "limit": "5000", "direction": "forward"})
    out = []
    for s in d["data"]["result"]:
        inst = s["stream"].get("instance")
        for ts, line in s["values"]:
            clean = re.sub(r"\x1b\[\d+m", "", line)
            if NOISE.search(clean):
                continue
            out.append((inst, clean[:300]))
    return out

def snapshot():
    sel = '{network="hoodi",job="beacon"}'
    return {
        "head": prom(f"beacon_head_slot{sel}"),
        "sync": prom(f"lodestar_sync_status{sel}"),
        "peers": prom(f"libp2p_peers{sel}"),
        "fin": prom(f"beacon_finalized_epoch{sel}"),
        "start": prom(f"process_start_time_seconds{sel}"),
    }

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--until", type=float, required=True)
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    logf = open(a.log, "a") if a.log else None
    def log(msg):
        line = time.strftime("%H:%M:%SZ", time.gmtime()) + " " + msg
        print(line, flush=True)
        if logf:
            logf.write(line + "\n"); logf.flush()

    base = snapshot()
    insts = set(base["head"])
    log(f"watch start: {len(insts)} beacon nodes, until {time.strftime('%H:%M:%SZ', time.gmtime(a.until))}")
    strikes = collections.Counter()
    last_loki = time.time() - a.interval
    errs_total = collections.Counter()
    max_lag = collections.Counter()
    while time.time() < a.until:
        time.sleep(a.interval)
        now = time.time()
        clock = int((now - GENESIS) // 12)
        ep = clock // 32
        try:
            s = snapshot()
            errs = loki_errors(last_loki, now)
        except Exception as e:  # transient Grafana failure: log and continue
            log(f"query failure: {e!r}")
            strikes["__query__"] += 1
            if strikes["__query__"] >= 4:
                log("ANOMALY: 4 consecutive query failures"); sys.exit(3)
            continue
        strikes["__query__"] = 0
        last_loki = now
        problems = []
        for i in sorted(insts):
            if i not in s["head"]:
                strikes[i + ":missing"] += 1
                if strikes[i + ":missing"] >= 2:
                    problems.append(f"{i}: no beacon_head_slot series (down/scrape gap)")
                continue
            strikes[i + ":missing"] = 0
            lag = clock - int(s["head"][i])
            max_lag[i] = max(max_lag[i], lag)
            strikes[i + ":lag"] = strikes[i + ":lag"] + 1 if lag > 4 else 0
            if strikes[i + ":lag"] >= 2:
                problems.append(f"{i}: head lag {lag} slots (head {int(s['head'][i])}, clock {clock})")
            if s["sync"].get(i, 3) != 3:
                strikes[i + ":sync"] += 1
                if strikes[i + ":sync"] >= 2:
                    problems.append(f"{i}: sync_status {int(s['sync'][i])}")
            else:
                strikes[i + ":sync"] = 0
            if s["peers"].get(i, 999) < 80:
                strikes[i + ":peers"] += 1
                if strikes[i + ":peers"] >= 2:
                    problems.append(f"{i}: peers {int(s['peers'][i])}")
            else:
                strikes[i + ":peers"] = 0
            if i in base["start"] and s["start"].get(i, 0) > base["start"][i] + 1:
                problems.append(f"{i}: process restarted at {time.strftime('%H:%M:%SZ', time.gmtime(s['start'][i]))}")
                base["start"][i] = s["start"][i]
            fin = s["fin"].get(i)
            if fin is not None and ep - fin > 4:
                strikes[i + ":fin"] += 1
                if strikes[i + ":fin"] >= 2:
                    problems.append(f"{i}: finalized epoch {int(fin)} vs clock epoch {ep}")
            else:
                strikes[i + ":fin"] = 0
        for inst, line in errs:
            errs_total[inst] += 1
        new_err_insts = {inst for inst, _ in errs}
        lags = [clock - int(v) for v in s["head"].values()]
        log(f"slot {clock} ep {ep} ({'post' if ep >= FORK_EPOCH else 'pre'}-fork): nodes {len(s['head'])}/{len(insts)} "
            f"lag max {max(lags) if lags else '-'} peers min {int(min(s['peers'].values())) if s['peers'] else '-'} "
            f"fin min {int(min(s['fin'].values())) if s['fin'] else '-'} new err/warn lines {len(errs)} on {len(new_err_insts)} nodes")
        for inst, line in errs[:8]:
            log(f"  err {inst}: {line}")
        if len(errs) >= 10 or len(new_err_insts) >= 3:
            problems.append(f"{len(errs)} non-noise err/warn lines on {len(new_err_insts)} nodes in last {a.interval}s")
        if problems:
            log("ANOMALY:\n  " + "\n  ".join(problems))
            sys.exit(3)
    log(f"checkpoint reached. max lag per node (top 5): {max_lag.most_common(5)}; err/warn lines by node: {dict(errs_total)}")

if __name__ == "__main__":
    main()
