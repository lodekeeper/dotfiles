import json, sys, collections, re
d = json.load(open(sys.argv[1]))
status = sys.argv[2] if len(sys.argv) > 2 else "skipped"
out = collections.Counter()
for f in d["testResults"]:
    for a in f["assertionResults"]:
        if a["status"] == status:
            name = a["fullName"]
            m = re.search(r"networking/(gossip_\w+)/pyspec_tests (gossip_\w+)$", name)
            key = (m.group(1), m.group(2).replace(m.group(1)+"__","")) if m else (name,"")
            out[key] += 1
            if len(sys.argv) > 3:
                msg = (a.get("failureMessages") or [""])[0].split("\n")[0][:220]
                print(name[-140:], "|", msg)
for (h, c), n in sorted(out.items()):
    print(f"{n:3} {h}/{c}")
