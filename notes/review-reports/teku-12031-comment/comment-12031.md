Found the trigger. Teku fetches the **genesis block** by root from a Lodestar peer. The signature check from #11995 marks it invalid, because the genesis block is unsigned (its signature is 96 zero bytes). That gives the peer a `LARGE_PENALTY`, which disconnects it with Goodbye 250 and, per `DefaultReputationManager`, bans it for 12h. The Lodestar response is correct. Teku builds its own genesis block the same way, with `BLSSignature.empty()` in `AnchorPoint`.

### A/B

Both arms are Teku master `3d5724f6` built locally, with log-only diagnostics: a WARN with the inputs of the check in `RecentBlocksFetchService`, and a WARN with a stack trace for every negative adjustment in `LibP2PPeer.adjustReputation`.
- **A:** `3d5724f6` + diagnostics
- **B:** the same + a revert of `ae60b9f58f` (#11995)

Same Lodestar/geth images and topology as your report above, alternating A and B one devnet at a time:
- enclave not CPU-limited: A __A_UNPINNED__, B __B_UNPINNED__
- every enclave container limited to 4 CPUs (the CI runner has 4 vCPUs): A __A_PINNED__, B __B_PINNED__

Every A penalty was a genesis block fetched by root. Both hits, attempt 7 (bootnode) and attempt 10 (node 3, the CI failure: node 2 and node 3 not connected at the end):

```
21:25:10.504 WARN LODEKEEPER-DIAG fetched block sig check valid=false peer=16Uiu2HAm1vuRo4b2NmmBgXJ96SDRQcxJ3xGp4JYcyHrH6YrpjUL4 root=0xddd4b34f2ba7357d0a6dd7c5876e77ed8a53dfd41c7f42db1b69c243dcd98ad6 slot=0 proposer=0 parent=0x0000000000000000000000000000000000000000000000000000000000000000 headStateSlot=6 forkInfo=ForkInfo{fork=Fork{epoch=0, previous_version=0x60000038, current_version=0x70000038}, genesisValidatorsRoot=0xe2e65e480e5d342757fc0060b9141d86db9693b5ce5dd82943d6e039a4e35882} signature=0x00…00 (96 zero bytes)
21:25:10.507 WARN LODEKEEPER-DIAG adjustReputation peer=16Uiu2HAm1vuRo4b2NmmBgXJ96SDRQcxJ3xGp4JYcyHrH6YrpjUL4 adjustment=LARGE_PENALTY shouldDisconnect=true
    at tech.pegasys.teku.networking.p2p.libp2p.LibP2PPeer.adjustReputation(LibP2PPeer.java:326)
    at tech.pegasys.teku.networking.p2p.peer.DelegatingPeer.adjustReputation(DelegatingPeer.java:127)
    at tech.pegasys.teku.beacon.sync.gossip.blocks.RecentBlocksFetchService.lambda$processFetchResult$7(RecentBlocksFetchService.java:250)

22:01:36.593 WARN LODEKEEPER-DIAG fetched block sig check valid=false peer=16Uiu2HAkurBpWEPPBTtnkAiYoFdxdKtCZ3iB41kaVDw4ywLDCMCz root=0xb635aa37a36f7f59524dc40838dfc1fac1d91866af82db7ebcdd2dd248313f32 slot=0 proposer=0 parent=0x0000000000000000000000000000000000000000000000000000000000000000 headStateSlot=3 signature=0x00…00 (96 zero bytes)
22:01:36.596 WARN LODEKEEPER-DIAG adjustReputation peer=16Uiu2HAkurBpWEPPBTtnkAiYoFdxdKtCZ3iB41kaVDw4ywLDCMCz adjustment=LARGE_PENALTY shouldDisconnect=true
    at tech.pegasys.teku.beacon.sync.gossip.blocks.RecentBlocksFetchService.lambda$processFetchResult$7(RecentBlocksFetchService.java:250)
```

Blocks after genesis that Teku fetched by root in other A runs passed the check (`valid=true` at slots 16, 23, 24 and 32). B logged no penalty at all.

### Reproduce

[Lodestar cl-interop harness at 55933b6c3b](https://github.com/ChainSafe/lodestar/tree/55933b6c3b647b1d6385a84e7571910be83b9493/scripts/kurtosis/cl-interop):

```sh
LODESTAR_IMAGE=chainsafe/lodestar@sha256:02f7246389c8a7fb5f36bb4ba3f7d10e5ae37f747b3e6771f6d326a326221792 \
EL_IMAGE=ethpandaops/geth@sha256:bf7abe989d78852403ad9143d7055f774729759a3ef9ffc8f58a5646424217d4 \
ENCLAVE=teku-repro ./scripts/kurtosis/cl-interop/run.sh teku <teku image> <teku image> fulu
```

In a second shell, limit every container of the enclave to 4 CPUs as it comes up. Without this I didn't hit it once in __A_UNPINNED_N__ runs:

```sh
while sleep 1; do
  for id in $(docker ps -q --filter network=kt-teku-repro); do
    docker inspect -f '{{index .Config.Labels "com.kurtosistech.enclave-id"}}' "$id" | grep -qv '<no value>' && docker update --cpuset-cpus 0-3 "$id" >/dev/null
  done
done
```

For a locally built Teku image, skip the `docker pull` of that image in `run.sh` (it can't be pulled). The goodbye happens before slot 8, and a run takes about 6 minutes. The signal is `lodestar_peer_goodbye_received_total{reason="Peer score too low"}` on the Lodestar bootnode or node 3 (`metrics-*.txt` in the output dir), and with node 3 also a failed verdict (`not connected ... at the end`). It hit __A_PINNED_HITS__ of the CPU-limited A runs, and about 4 of 9 nightly CI attempts since 12-18.

### Suggestion

Skip the check for the genesis block (slot 0 has no proposer signature), or more generally for a block the node already has as its anchor. I haven't traced which of the pools subscribed to `requestRecentBlock` asks for the genesis root this early, so that may be worth a look too.
