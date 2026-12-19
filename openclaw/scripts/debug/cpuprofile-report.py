#!/usr/bin/env python3
"""Summarize a V8 .cpuprofile (Lodestar write_profile output).

Usage: cpuprofile-report.py <file.cpuprofile> [--top N] [--json out.json]
Reads only the given file; writes only --json if passed.
"""
import argparse, json, re, collections

SPECIAL = {"(idle)", "(garbage collector)", "(program)", "(root)"}

def category(cf, fine=True):
    name, url = cf["functionName"], cf["url"]
    if name in SPECIAL:
        return name
    if not url:
        return "(native/builtin)"
    if url.startswith("node:"):
        return "node:" + url[5:].split("/")[0] if not url.startswith("node:internal") else "node:internal/" + url.split("/")[1]
    if url.startswith("wasm://"):
        return "wasm"
    if "/node_modules/" in url:
        rest = url.rsplit("/node_modules/", 1)[1].split("/")
        return rest[0] + "/" + rest[1] if rest[0].startswith("@") else rest[0]
    m = re.search(r"/packages/([^/]+)/lib/(.*)$", url)
    if m:
        pkg, path = m.group(1), m.group(2).split("/")
        if not fine:
            return "@lodestar/" + pkg
        depth = 2 if pkg == "beacon-node" else 1
        sub = "/".join(path[:depth]) if len(path) > depth else path[0].replace(".js", "")
        return f"{pkg}/{sub}"
    return url

def fkey(cf):
    url = cf["url"]
    short = url.split("/node_modules/")[-1] if "/node_modules/" in url else re.sub(r"^.*/packages/", "", url)
    return f'{cf["functionName"] or "(anonymous)"} {short}:{cf["lineNumber"] + 1}'

def load(path):
    p = json.load(open(path))
    nodes = {n["id"]: n for n in p["nodes"]}
    parent = {}
    for n in p["nodes"]:
        for c in n.get("children", []):
            parent[c] = n["id"]
    samples, deltas = p["samples"], p["timeDeltas"]
    self_us = collections.Counter()
    # sample i lasts until sample i+1 (DevTools convention)
    for i, nid in enumerate(samples):
        d = deltas[i + 1] if i + 1 < len(deltas) else 0
        self_us[nid] += max(d, 0)
    return p, nodes, parent, self_us

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--json")
    a = ap.parse_args()
    p, nodes, parent, self_us = load(a.profile)
    total = sum(self_us.values())
    idle = sum(t for nid, t in self_us.items() if nodes[nid]["callFrame"]["functionName"] == "(idle)")
    busy = total - idle
    by_fn_self, by_fn_incl = collections.Counter(), collections.Counter()
    by_cat, by_pkg = collections.Counter(), collections.Counter()
    for nid, t in self_us.items():
        cf = nodes[nid]["callFrame"]
        if cf["functionName"] == "(idle)":
            continue
        by_fn_self[fkey(cf)] += t
        by_cat[category(cf)] += t
        by_pkg[category(cf, fine=False)] += t
        seen, cur = set(), nid
        while cur is not None:
            k = fkey(nodes[cur]["callFrame"])
            if k not in seen:
                seen.add(k)
                by_fn_incl[k] += t
            cur = parent.get(cur)
    ms = lambda us: us / 1000
    out = {
        "file": a.profile, "duration_s": (p["endTime"] - p["startTime"]) / 1e6,
        "busy_pct": 100 * busy / total, "busy_ms": ms(busy),
        "gc_pct_of_busy": 100 * by_cat["(garbage collector)"] / busy,
        "top_self": [(k, ms(v), 100 * v / busy) for k, v in by_fn_self.most_common(a.top)],
        "top_incl": [(k, ms(v), 100 * v / busy) for k, v in by_fn_incl.most_common(a.top + 25)
                     if not k.startswith("(root)")],
        "by_category": [(k, ms(v), 100 * v / busy) for k, v in by_cat.most_common(40)],
        "by_package": [(k, ms(v), 100 * v / busy) for k, v in by_pkg.most_common(30)],
    }
    print(f"{a.profile}\n duration {out['duration_s']:.1f}s busy {out['busy_pct']:.1f}% ({out['busy_ms']/1000:.1f}s) GC {out['gc_pct_of_busy']:.1f}% of busy")
    for title, key in (("BY PACKAGE (self)", "by_package"), ("BY AREA (self)", "by_category"),
                       ("TOP SELF", "top_self"), ("TOP INCLUSIVE", "top_incl")):
        print(f"\n== {title} (% of busy) ==")
        for k, v, pct in out[key]:
            print(f" {pct:6.2f}% {v:10.0f}ms  {k}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)

if __name__ == "__main__":
    main()
