import sys, os, yaml, collections
root = sys.argv[1]
for dirpath, dirs, files in os.walk(root):
    if "meta.yaml" not in files or "/networking/gossip_" not in dirpath:
        continue
    meta = yaml.safe_load(open(os.path.join(dirpath, "meta.yaml")))
    blocks = meta.get("blocks") or []
    payloads = {b.get("payload") for b in blocks if b.get("payload")}
    msgs = [m["message"] for m in meta.get("messages", [])]
    overlap = [m for m in msgs if m in payloads]
    counts = collections.Counter(msgs)
    dup = {k: v for k, v in counts.items() if v > 1}
    flags = {k for b in blocks for k in b if k in ("pending", "late")}
    rel = os.path.relpath(dirpath, root)
    if overlap:
        exp = [(m["message"][:40], m["expected"]) for m in meta["messages"] if m["message"] in payloads]
        print("OVERLAP", rel, "dups=", {k[:40]: v for k, v in dup.items() if k in payloads}, exp)
    if flags:
        print("FLAGS", sorted(flags), rel)
