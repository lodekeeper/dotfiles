import json, os, urllib.parse, urllib.request, datetime
G="https://grafana-lodestar.chainsafe.io"; T=os.environ["GRAFANA_TOKEN"]
def q(expr, t):
    u=f"{G}/api/datasources/proxy/1/api/v1/query?"+urllib.parse.urlencode({"query":expr,"time":t})
    r=urllib.request.Request(u, headers={"Authorization":"Bearer "+T})
    return json.load(urllib.request.urlopen(r))["data"]["result"]
ts=lambda s: int(datetime.datetime.fromisoformat(s+"+00:00").timestamp())
# custody 4 phases swap builds; P3 supernode, no swap yet
phases=[("P1 custody 4","2026-12-07T23:30","2026-12-09T05:45","nogroup-rs2000-2"),
        ("P2 custody 4","2026-12-09T08:00","2026-12-10T05:30","nogroup-rs2000-3"),
        ("P3 supernode","2026-12-10T07:00","2026-12-10T12:30","nogroup-rs2000-3")]
sel='instance=~"nogroup-rs2000-[23]"'
topics=["beacon_block","data_column_sidecar","beacon_attestation","beacon_aggregate_and_proof"]
res={}
for name,a,b,br in phases:
    end=ts(b); secs=end-ts(a); w=f"{secs//60}m"
    print(f"## {name} {a} -> {b} UTC, branch on {br}")
    dup=q(f'sum by (instance,topic) (increase(gossipsub_pre_validation_duplicate_total{{{sel}}}[{w}]))', end)
    tot=q(f'sum by (instance,topic) (increase(gossipsub_msg_received_prevalidation_total{{{sel}}}[{w}]))', end)
    D={(r["metric"]["instance"],r["metric"]["topic"]):float(r["value"][1]) for r in dup}
    Tt={(r["metric"]["instance"],r["metric"]["topic"]):float(r["value"][1]) for r in tot}
    for t in topics:
        vals={}
        for inst in ("nogroup-rs2000-2","nogroup-rs2000-3"):
            d=D.get((inst,t)); tt=Tt.get((inst,t))
            if d is None or not tt: continue
            vals["branch" if inst==br else "base"]=(d/(tt-d), tt-d)
        if len(vals)==2:
            chg=vals["branch"][0]/vals["base"][0]-1
            print(f'  {t:28s} dup/unique base={vals["base"][0]:.2f} branch={vals["branch"][0]:.2f} change={chg*100:+.1f}%  (unique base={vals["base"][1]:.0f} branch={vals["branch"][1]:.0f})')
    for m,label in (("gossipsub_rpc_sent_idontwant_total","IDONTWANT RPCs sent"),("gossipsub_idontwant_rcv_msgids_total","IDONTWANT msgids received")):
        r=q(f'sum by (instance) (increase({m}{{{sel}}}[{w}]))', end)
        v={("branch" if x["metric"]["instance"]==br else "base"): float(x["value"][1])/secs for x in r}
        print(f'  {label:28s} base={v["base"]:.1f}/s branch={v["branch"]:.1f}/s ratio={v["branch"]/v["base"]:.2f}x')
    r=q(f'sum by (instance) (increase(libp2p_data_transfer_bytes_total{{{sel},direction="in"}}[{w}]))', end)
    if r:
        v={("branch" if x["metric"]["instance"]==br else "base"): float(x["value"][1])/secs/1e6*8 for x in r}
        print(f'  libp2p download              base={v.get("base",0):.2f} Mbit/s branch={v.get("branch",0):.2f} Mbit/s')
