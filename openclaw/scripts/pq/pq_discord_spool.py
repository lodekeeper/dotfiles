#!/usr/bin/env python3
"""Spool writer for the `pq-cl live reader` automation (Discord-created, so it can read Eth R&D live).

The automation's script payload reads Eth R&D #pq-cl / #pq-networking and their active threads
via the message tool, then calls `pq_discord_spool.py append` with ONE JSON object on stdin:

  {"checkedAt": iso, "startedAt": iso, "baseline": bool, "messages": [
     {"id", "ts", "channel", "where", "author", "authorName", "text", "url", "replyTo"}, ...],
   "threadsRead": n, "deferred": n, "reads": n, "dropped": n}

It appends unseen messages (dedupe by Discord id) to discord-live.jsonl with a monotonic `seq`,
and rewrites discord-live.health.json (lastOkAt, startedAt, seq, recent ids, last-run counters).
`scripts/pq/pq_devnet_watch.py` consumes the spool by seq and uses the health file to decide
whether the archive still has to cover those channels.

Usage:
  pq_discord_spool.py append [--dir DIR] < input.json
  pq_discord_spool.py status [--dir DIR]
"""
import argparse
import json
import os
import sys
import tempfile

DEFAULT_DIR = os.path.expanduser("~/.openclaw/workspace/memory/pq-devnet-watch")
SPOOL = "discord-live.jsonl"
HEALTH = "discord-live.health.json"
RECENT_IDS = 1000
ROTATE_BYTES = 2 * 1024 * 1024
KEEP_LINES = 3000


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def atomic_write(path, text):
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=os.path.basename(path))
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def cmd_append(d):
    raw = sys.stdin.read()
    if not raw.strip():
        print(json.dumps({"ok": False, "error": "empty stdin"}))
        return 2
    inp = json.loads(raw)
    os.makedirs(d, exist_ok=True)
    spool_p, health_p = os.path.join(d, SPOOL), os.path.join(d, HEALTH)
    health = load_json(health_p, {})
    seq = int(health.get("seq", 0))
    recent = list(health.get("recentIds", []))
    seen = set(recent)

    new = []
    for m in sorted(inp.get("messages", []), key=lambda m: (len(m["id"]), m["id"])):
        if m["id"] in seen:
            continue
        seq += 1
        rec = {"seq": seq, **{k: m.get(k) for k in ("id", "ts", "channel", "where", "author", "authorName", "text", "url", "replyTo")}}
        new.append(rec)
        seen.add(m["id"])
        recent.append(m["id"])

    if new:
        with open(spool_p, "a") as f:
            for rec in new:
                f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
        if os.path.getsize(spool_p) > ROTATE_BYTES:
            with open(spool_p) as f:
                lines = f.readlines()[-KEEP_LINES:]
            atomic_write(spool_p, "".join(lines))
    elif not os.path.exists(spool_p):
        open(spool_p, "a").close()

    health = {
        "lastOkAt": inp.get("checkedAt"),
        "startedAt": health.get("startedAt") or inp.get("startedAt") or inp.get("checkedAt"),
        "seq": seq,
        "lastRun": {
            "baseline": bool(inp.get("baseline")),
            "new": len(new),
            "received": len(inp.get("messages", [])),
            "threadsRead": inp.get("threadsRead", 0),
            "deferred": inp.get("deferred", 0),
            "reads": inp.get("reads", 0),
            "dropped": inp.get("dropped", 0),
        },
        "recentIds": recent[-RECENT_IDS:],
    }
    atomic_write(health_p, json.dumps(health, separators=(",", ":")))
    print(json.dumps({"ok": True, "new": len(new), "seq": seq, "lastOkAt": health["lastOkAt"]}))
    return 0


def cmd_status(d):
    health = load_json(os.path.join(d, HEALTH), None)
    if health is None:
        print(json.dumps({"ok": False, "error": "no health file yet"}))
        return 1
    health = dict(health)
    health["recentIds"] = len(health.get("recentIds", []))
    print(json.dumps(health, indent=2))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["append", "status"])
    ap.add_argument("--dir", default=DEFAULT_DIR, help="spool directory (default: memory/pq-devnet-watch)")
    args = ap.parse_args()
    return cmd_append(args.dir) if args.cmd == "append" else cmd_status(args.dir)


if __name__ == "__main__":
    sys.exit(main())
