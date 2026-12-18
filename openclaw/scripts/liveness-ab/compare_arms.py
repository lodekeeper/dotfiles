#!/usr/bin/env python3
"""Compare liveness A/B arms from saved logs. Read-only. usage: compare_arms.py <ab-dir> <arm> [<arm> ...]"""
import re, sys, pathlib
ANSI = re.compile(r"\x1b\[[0-9;]*m")
def lines(p):
    return [ANSI.sub("", l) for l in p.read_text(errors="replace").splitlines()] if p.exists() else []
def hhmmss(l):
    m = re.match(r"\d{4}-\d{2}-\d{2}T(\d{2}:\d{2}:\d{2})", l)
    return m.group(1) if m else None
ab = pathlib.Path(sys.argv[1])
for arm in sys.argv[2:]:
    d = ab / arm
    run = lines(d / "run.log")
    ev = [m.groups() for l in run for m in [re.match(r"\[\S+ (\d{2}:\d{2}:\d{2})\] (.*)", l)] if m]
    first = lambda pred: next((ts for ts, msg in ev if pred(msg.strip())), None)
    t = {"halting VCs": first(lambda m: m.startswith("halting VCs")), "restarting VCs": first(lambda m: m == "restarting VCs"), "done": first(lambda m: m == "done")}
    halt, restart, done = t["halting VCs"], t["restarting VCs"], t["done"]
    vc = [l for n in range(1, 5) for l in lines(d / f"vc-{n}.log")]
    cl = [l for n in range(1, 5) for l in lines(d / f"cl-{n}.log")]
    after = lambda ls: [l for l in ls if (hhmmss(l) or "") >= restart]
    syncing = sum(1 for l in after(vc) if re.search(r"Node is syncing|is syncing", l))
    published = sorted({int(m.group(1)) for l in after(vc) for m in [re.search(r"Published (?:beacon )?block slot=(\d+)", l)] if m})
    fallen = sum(1 for l in cl if "Node sync has fallen behind" in l)
    unsub = sum(1 for l in cl if "Un-subscribed gossip core topics" in l)
    resub = sum(1 for l in after(cl) if "Subscribed gossip core topics" in l and "Un-" not in l)
    tl = lines(d / "timeline.txt")
    def at(ts):
        c = [l for l in tl if l[:8] <= ts]
        return c[-1] if c else None
    def heads(l):
        return re.findall(r"(n\d) head=(\d+) fin=(\d+) (\w+)/(\d+)", l or "")
    states_halt = sorted({s for l in tl if halt <= l[:8] < restart for _, _, _, s, _ in heads(l)})
    print(f"== {arm}: halt {halt}, restart {restart}, done {done}")
    print(f"  at restart: {[(n, int(h), int(f), s, int(dist)) for n, h, f, s, dist in heads(at(restart))]}")
    print(f"  at end:     {[(n, int(h), int(f), s, int(dist)) for n, h, f, s, dist in heads(tl[-1] if tl else None)]}")
    print(f"  states during halt: {states_halt}")
    print(f"  VC 'is syncing' errors after restart (4 VCs): {syncing}")
    print(f"  blocks published after restart: {len(published)} (slots {published[:3]}..{published[-3:]})")
    print(f"  CL 'Node sync has fallen behind': {fallen}, 'Un-subscribed gossip core topics': {unsub}, resubscribed after restart: {resub}")
