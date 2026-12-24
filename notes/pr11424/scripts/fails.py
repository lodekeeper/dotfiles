import json, sys, re, collections
d = json.load(open(sys.argv[1]))
c = collections.Counter()
for f in d["testResults"]:
    for a in f["assertionResults"]:
        if a["status"] != "failed":
            continue
        m = (a.get("failureMessages") or [""])[0]
        g = re.search(r"Unexpected gossip result for (gossip_\w+)/(gossip_\w+)/(\w+?)(?:_0x[0-9a-f]+)?(?: expected=(\w+) got=(\w+))?\n", m + "\n")
        if g:
            h, case, msg, exp, got = g.groups()
            c[(h, case.replace(h + "__", ""), msg, exp, got)] += 1
        else:
            first = re.sub(r"\s+at .*", "", m).split("\n")[0][:200]
            c[("ERR", a["fullName"].split(" ")[-1][:90], first, None, None)] += 1
for k, v in sorted(c.items()):
    h, case, msg, exp, got = k
    print(f"{v:3} {h}/{case} [{msg}] {exp}->{got}" if exp else f"{v:3} {h}/{case} [{msg}]")
