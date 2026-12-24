import sys, os, yaml, collections
root = sys.argv[1]
c = collections.Counter()
for dirpath, dirs, files in os.walk(root):
    if "meta.yaml" not in files or "/networking/gossip_" not in dirpath:
        continue
    meta = yaml.safe_load(open(os.path.join(dirpath, "meta.yaml")))
    cp = meta.get("finalized_checkpoint")
    if not cp:
        continue
    kind = "root" if "root" in cp and "block" not in cp else "block"
    parts = os.path.relpath(dirpath, root).split("/")
    fork, handler, case = parts[0], parts[2], parts[-1]
    c[(kind, handler, case.replace(handler + "__", ""), cp.get("epoch"))] += 1
for (kind, handler, case, epoch), n in sorted(c.items()):
    print(f"{kind:5} epoch={epoch} forks={n} {handler}/{case}")
