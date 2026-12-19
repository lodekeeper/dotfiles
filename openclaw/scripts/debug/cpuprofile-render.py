#!/usr/bin/env python3
"""Render a flame graph + per-slot heatmap PNG from a Lodestar .cpuprofile.

Usage: cpuprofile-render.py <file.cpuprofile> --end-iso <profile end, UTC ISO> --out <prefix>
       [--genesis 1742213400] [--title TEXT]
Writes <prefix>.flame.png and <prefix>.heatmap.png only.
"""
import argparse, collections, datetime as dt, importlib.util, json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

spec = importlib.util.spec_from_file_location("r", os.path.join(os.path.dirname(__file__), "cpuprofile-report.py"))
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)

GROUPS = [  # (label, color, predicate on coarse package category)
    ("lodestar", "#4C78A8", lambda c: c.startswith("@lodestar/")),
    ("gossipsub", "#F58518", lambda c: c == "@libp2p/gossipsub"),
    ("libp2p transport/mux/noise/quic", "#FFBF79", lambda c: c.startswith(("@libp2p/", "@chainsafe/libp2p", "libp2p", "it-", "uint8arraylist", "protons", "@chainsafe/as-chacha", "main-event", "@multiformats", "uint8arrays", "p-event", "@noble"))),
    ("ssz / merkle", "#54A24B", lambda c: c.startswith(("@chainsafe/ssz", "@chainsafe/persistent", "@chainsafe/as-sha256", "@chainsafe/hashtree"))),
    ("metrics (prom-client)", "#B279A2", lambda c: "prom" in c),
    ("logging", "#9D755D", lambda c: c in ("winston", "winston-transport", "logform", "fecha", "moment", "@colors/colors", "readable-stream", "triple-beam", "safe-stable-stringify")),
    ("native / VM / GC", "#E45756", lambda c: c in ("(native/builtin)", "(program)", "(garbage collector)", "wasm")),
    ("node core", "#BAB0AC", lambda c: c.startswith("node:")),
    ("other deps", "#72B7B2", lambda c: True),
]

def group_of(cf):
    c = r.category(cf, fine=False)
    for label, color, pred in GROUPS:
        if pred(c):
            return label, color

def short(cf):
    n = cf["functionName"] or "(anon)"
    return n

def flame(p, nodes, parent, self_us, out, title):
    children = collections.defaultdict(list)
    for n in p["nodes"]:
        for c in n.get("children", []):
            children[n["id"]].append(c)
    incl = {}
    def total(nid):
        if nid in incl: return incl[nid]
        if nodes[nid]["callFrame"]["functionName"] == "(idle)":
            incl[nid] = 0; return 0
        # iterative-safe enough: depth is bounded (<300)
        t = self_us.get(nid, 0) + sum(total(c) for c in children[nid])
        incl[nid] = t; return t
    import sys; sys.setrecursionlimit(10000)
    root = p["nodes"][0]["id"]
    busy = total(root)
    minw = busy * 0.0008
    rects, maxd = [], 0
    stack = [(root, 0, 0.0)]
    while stack:
        nid, d, x = stack.pop()
        w = incl[nid]
        if w < minw: continue
        cf = nodes[nid]["callFrame"]
        rects.append((x, d, w, cf)); maxd = max(maxd, d)
        cx = x
        for c in sorted(children[nid], key=lambda c: -incl[c]):
            stack.append((c, d + 1, cx)); cx += incl[c]
    W, rowh = 24.0, 0.2
    fig, ax = plt.subplots(figsize=(W, max(6, (maxd + 3) * rowh)), dpi=110)
    px_per_us = W * 110 / busy
    for x, d, w, cf in rects:
        if d == 0:
            label, color = "all busy CPU", "#cccccc"
        else:
            label, color = group_of(cf)
        ax.add_patch(Rectangle((x, d), w, 0.95, facecolor=color, edgecolor="white", linewidth=0.3))
        chars = int(w * px_per_us / 6.2)
        if chars >= 4:
            txt = "all busy CPU" if d == 0 else short(cf)
            pct = 100 * w / busy
            txt = f"{txt} {pct:.1f}%" if chars > len(txt) + 6 else txt
            ax.text(x + busy * 0.001, d + 0.45, txt[:chars], fontsize=6.3, va="center", clip_on=True)
    ax.set_xlim(0, busy); ax.set_ylim(maxd + 1, 0)
    ax.axis("off")
    handles = [Rectangle((0, 0), 1, 1, color=c) for _, c, _ in GROUPS]
    ax.legend(handles, [g for g, _, _ in GROUPS], loc="lower right", ncol=3, fontsize=8, frameon=True)
    ax.set_title(title + f" — icicle (callers on top), width = share of busy CPU ({busy/1e6:.1f}s busy)", fontsize=11, loc="left")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)

def heatmap(p, nodes, self_us_unused, out, title, end_iso, genesis, rows=16):
    samples, deltas = p["samples"], p["timeDeltas"]
    end_wall = dt.datetime.fromisoformat(end_iso.replace("Z", "+00:00")).timestamp()
    t_end_mono = p["endTime"] / 1e6
    t = p["startTime"] / 1e6
    cat_cache = {}
    def cat(nid):
        if nid not in cat_cache:
            cf = nodes[nid]["callFrame"]
            if cf["functionName"] == "(idle)": cat_cache[nid] = None
            else:
                c = r.category(cf)
                cat_cache[nid] = c
        return cat_cache[nid]
    per = collections.defaultdict(lambda: collections.Counter())
    tot = collections.Counter()
    for i, nid in enumerate(samples):
        t += deltas[i] / 1e6
        d = deltas[i + 1] if i + 1 < len(deltas) else 0
        c = cat(nid)
        if c is None or d <= 0: continue
        wall = end_wall - (t_end_mono - t)
        slot = int((wall - genesis) // 12)
        per[slot][c] += d; tot[c] += d
    slots = sorted(per)
    top = [c for c, _ in tot.most_common(rows)]
    M = np.zeros((len(top) + 1, len(slots)))
    for j, s in enumerate(slots):
        for c, v in per[s].items():
            i = top.index(c) if c in top else len(top)
            M[i, j] += v / 1000
    labels = top + ["other"]
    fig, ax = plt.subplots(figsize=(16, 0.42 * len(labels) + 2.2), dpi=110)
    im = ax.imshow(M, aspect="auto", cmap="inferno", interpolation="nearest")
    ax.set_yticks(range(len(labels)), [f"{l}  ({M[k].sum()/1000:.1f}s)" for k, l in enumerate(labels)], fontsize=8)
    ax.set_xticks(range(len(slots)), [str(s) if (s % 4 == 0 or s % 32 == 0) else "" for s in slots], fontsize=7, rotation=60)
    for j, s in enumerate(slots):
        if s % 32 == 0:
            ax.axvline(j - 0.5, color="cyan", linewidth=1.2)
            ax.text(j - 0.4, -0.7, f"epoch {s//32}", color="teal", fontsize=8)
    busy_per_slot = M.sum(axis=0)
    ax.set_xlabel("slot (first/last columns are partial)  |  busy ms per slot: min %.0f, median %.0f, max %.0f" % (busy_per_slot[1:-1].min(), np.median(busy_per_slot[1:-1]), busy_per_slot[1:-1].max()), fontsize=8)
    cb = fig.colorbar(im, ax=ax, pad=0.01); cb.set_label("CPU ms in slot", fontsize=8)
    ax.set_title(title + " — CPU ms per slot by area (self time)", fontsize=11, loc="left")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile"); ap.add_argument("--end-iso", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--genesis", type=int, default=1742213400); ap.add_argument("--title", default="")
    a = ap.parse_args()
    p, nodes, parent, self_us = r.load(a.profile)
    flame(p, nodes, parent, self_us, a.out + ".flame.png", a.title)
    heatmap(p, nodes, self_us, a.out + ".heatmap.png", a.title, a.end_iso, a.genesis)
    print("wrote", a.out + ".flame.png", a.out + ".heatmap.png")

if __name__ == "__main__":
    main()
