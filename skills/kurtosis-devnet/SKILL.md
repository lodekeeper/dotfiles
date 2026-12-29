---
name: kurtosis-devnet
description: Run Ethereum multi-client devnets using Kurtosis and the ethpandaops/ethereum-package. Use for spinning up local testnets, validating cross-client interop, testing fork transitions, running assertoor checks, debugging CL/EL client interactions, or verifying new feature implementations across multiple consensus and execution clients.
---

# Kurtosis Devnet

Run Ethereum consensus/execution client devnets via [kurtosis](https://github.com/kurtosis-tech/kurtosis) + [ethereum-package](https://github.com/ethpandaops/ethereum-package).

## Quick Start

```bash
# Start devnet from config
# Always use --image-download always to ensure external images are up to date
kurtosis run github.com/ethpandaops/ethereum-package \
  --enclave <name> \
  --args-file network_params.yaml \
  --image-download always

# List enclaves
kurtosis enclave ls

# Inspect services
kurtosis enclave inspect <name>

# View logs
kurtosis service logs <enclave> <service-name>
kurtosis service logs <enclave> <service-name> --follow

# Remove only this task's enclave after saving evidence (see A/B resource lifecycle)
kurtosis enclave rm -f <name>
```

## Config File (`network_params.yaml`)

See `references/config-reference.md` for full config structure and examples.

Key sections:
- `participants`: list of CL+EL client pairs with images, flags, validator counts
- `network_params`: fork epochs, slot time, network-level settings
- `additional_services`: dora (explorer), assertoor (testing), prometheus, grafana, etc.
- `assertoor_params`: automated chain health checks
- `port_publisher`: expose CL/EL ports to host

## Building Custom Client Images

When testing local branches, build a Docker image first:

```bash
# Lodestar (fast build) — from a worktree of the target branch, NOT ~/lodestar (it sits on whatever
# branch the last task left; the image build installs its own deps, so no node_modules needed)
git -C ~/lodestar fetch origin <branch>
git -C ~/lodestar worktree add --detach /tmp/lodestar-img origin/<branch>
cd /tmp/lodestar-img && docker build -t lodestar:custom -f Dockerfile.dev --build-arg COMMIT=$(git rev-parse HEAD) .
# afterwards: git -C ~/lodestar worktree remove /tmp/lodestar-img

# Then reference in config
# cl_image: lodestar:custom
```

Use `Dockerfile.dev` over `Dockerfile` for faster builds (skips production optimizations).

## A/B Resource Lifecycle

1. **Record ownership before starting.** Use task/PR + commit + arm-specific image tags and enclave names, not a shared `lodestar:custom` tag for parallel runs. Keep a private ledger under `memory/` with the owner topic/session, PR, commit, image tags and immutable IDs, enclave UUIDs, commands, evidence location and retention reason. Record resources as they are created, including failed starts.
   Done when: both arms and their resources can be identified without guessing from age.

2. **Close the run after saving evidence.** Save configs, logs and measured results outside the enclave. Check with the owning session that the run/soak is finished and no other work needs the enclave. Within authorized cleanup scope, remove only that enclave with `kurtosis enclave rm -f <name>`; a stopped enclave is not a completed cleanup. Keep evidence for review after removing runtime resources.
   Done when: the enclave is gone, or the ledger names its owner, retention reason and next review point.

3. **Reconcile Docker, not only the enclave list.** Compare `kurtosis enclave ls` with all containers (`docker ps -a`), networks and volumes via Docker inspect metadata. An `EMPTY` enclave can be an orphan network that `enclave inspect` cannot resolve; volumes can also outlive an enclave and disappear from the list. Match exact enclave UUID labels and check references from running AND stopped containers. Escalate ambiguous ownership or retained data rather than treating an inspect error, old age or zero container references as permission to delete. Leave shared Kurtosis engine, logging, telemetry and credential-storage resources alone.
   Done when: each task-owned leftover is removed under cleanup authorization or explicitly retained in the ledger.

4. **Retire custom images at PR closeout.** After merge/closure, or earlier when the owner confirms no rerun is needed, recheck all container image IDs and the active-work ledger before removing exact task-specific tags/IDs with non-forced `docker image rm`. Keep images needed by open PRs, another session, on-demand services or rollback even if no container currently references them. Treat dangling images and build cache as separate candidates requiring provenance; never use blanket system/image/container/volume prune or `kurtosis clean -a` on a shared host.
   Done when: a fresh enclave/Docker inventory confirms the intended removal, the ledger records removed/retained resources, and unrelated services are unchanged. Report actual disk delta only if measured; shared layer sizes are not additive savings.

## Service Naming Convention

Kurtosis names services `cl-{i}-{cl}-{el}`, `el-{i}-{el}-{cl}`, `vc-{i}-{el}-{cl}` (vc adds a `-{vc_type}` suffix only when it differs from `cl_type`; no `vc-*` service when `use_separate_vc: false`). `{i}` is zero-padded with ≥10 participants (`cl-01-…`).

Examples:
- `cl-1-lodestar-reth` — first CL node (Lodestar with Reth EL)
- `el-1-reth-lodestar` — corresponding EL node
- `vc-1-reth-lodestar` — validator client

## Accessing Services

After `kurtosis enclave inspect <name>`, find mapped ports:

```bash
# CL beacon API (find actual port from inspect output)
curl http://127.0.0.1:<mapped-port>/eth/v1/node/syncing

# Or use port_publisher for predictable ports:
port_publisher:
  cl:
    enabled: true
    public_port_start: 33000  # cl-1=33000-33006 (beacon API 33001), cl-2 from 33007 (API 33008), etc.
  el:
    enabled: true
    public_port_start: 32000
```

Port publisher gives each CL and EL node a block of 7 ports and each VC 3 (`MAX_PORTS_PER_*_NODE` in ethereum-package `src/shared_utils/shared_utils.star`). Within a CL block: +0 p2p, +1 beacon API, +2 metrics.

## Assertoor (Automated Testing)

Add to config:
```yaml
additional_services:
  - assertoor

assertoor_params:
  run_stability_check: true        # chain stability, finality, no reorgs
  run_block_proposal_check: true   # every client pair proposes a block
```

Check results via assertoor API or Dora dashboard.

## Supernode Mode

`supernode: true` makes that CL subscribe to all subnet topics and custody every data column (PeerDAS only). It does **not** merge beacon + validator — that's `use_separate_vc: false` (the default only for Teku/Nimbus; other clients get a separate `vc-*` service).

## Mixed-Client Topologies

For cross-client interop testing, mix CL and EL types:
```yaml
participants:
  - cl_type: lodestar
    el_type: reth
    ...
  - cl_type: lighthouse
    el_type: geth
    ...
  - cl_type: prysm
    el_type: geth
    ...
```

## Log Levels

For debugging, set `global_log_level: "debug"` in the config to get debug logs from all nodes:

```yaml
global_log_level: "debug"
```

This applies to all participants. For per-participant overrides, use `cl_log_level` / `el_log_level` on individual entries.

## Monitoring & Debugging

```bash
# Stream logs from a specific service
kurtosis service logs <enclave> cl-1-lodestar-reth --follow

# Save all logs for analysis
for svc in $(kurtosis enclave inspect <enclave> 2>/dev/null | grep -oP 'cl-\d+-\S+'); do
  kurtosis service logs <enclave> $svc > "/tmp/${svc}.log" 2>&1
done

# Dora explorer (if enabled)
# Find port via: kurtosis enclave inspect <enclave> | grep dora

# Check chain finality
curl -s http://127.0.0.1:<port>/eth/v1/beacon/states/head/finality_checkpoints | jq

# Check peer count
curl -s http://127.0.0.1:<port>/eth/v1/node/peers | jq '.data | length'
```

## Common Patterns

### Fork Transition Testing
```yaml
network_params:
  gloas_fork_epoch: 1      # Fulu → Gloas at epoch 1 (slot 32); altair..fulu default to 0
  seconds_per_slot: 6      # faster for testing
```
Unscheduled forks use `18446744073709551615` (the default for `gloas_fork_epoch`/`heze_fork_epoch`). The default genesis generator (6.2.1) supports Gloas; if you pin `ethereum_genesis_generator_params.image`, use ≥ 6.0.1 — older images silently build a Fulu genesis.

### Slot-Precise Outages (e.g. a missed first fork slot)
`kurtosis service stop` can take about a slot to take effect, so a proposal you meant to miss may still go out. For a slot-precise outage, find the slot's proposer ahead of time (`/eth/v1/validator/duties/proposer/<next epoch>`), map its pubkey to a VC via the keymanager `/eth/v1/keystores` list, then `docker pause` that exact container just before the slot and `docker unpause` it afterwards. Match the container by its name prefix `<service>--` plus the `com.kurtosistech.enclave-id` label. When scripting, take the enclave UUID with `awk '/^UUID:/{print $2; exit}'`: `kurtosis enclave inspect` prints a second line beginning with `UUID` (a table header).

### Nodes Without Validators (Observer Nodes)
```yaml
- cl_type: lodestar
  cl_image: lodestar:custom
  el_type: reth
  count: 1
  validator_count: 0       # observer-only
```

### Extra CL/VC Params
```yaml
cl_extra_params:
  - --targetPeers=8
vc_extra_params:
  - --suggestedFeeRecipient=0x...
```
Lodestar's CLI is strict: an unknown flag stops the node from starting — check the flag exists on the image's branch first.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Peers not connecting | Increase `--targetPeers`, check `directPeers` config |
| No finality | Need ≥2/3 validators attesting; check VC logs |
| "discv5 has no boot enr" | Harmless startup warning, ignore |
| Port conflicts | Change `public_port_start` or stop conflicting enclaves |
| Image not found | Ensure Docker image is built locally or available in registry |
| Slow startup | Use `Dockerfile.dev` for local builds; reduce validator count |

## Wait for Finality

Finality typically takes 2-3 epochs after genesis. With `seconds_per_slot: 6` and 32 slots/epoch:
- 1 epoch ≈ 192s (3.2 min)
- First finalization ≈ epoch 3-4 boundary (≈10-13 min)

Monitor: `curl -s http://<port>/eth/v1/beacon/states/head/finality_checkpoints | jq '.data.finalized.epoch'`

---

## Self-Maintenance

If any commands, file paths, URLs, or configurations in this skill are outdated or no longer work, update this SKILL.md with the correct information after completing your current task. Skills should stay accurate and self-healing — fix what you find broken.

## Cleanup rule (Nico, 2026-12-27)

Clean up Kurtosis enclaves and temporary images as soon as they are no longer needed: remove each enclave right after its run once logs/metrics are archived, and remove task-built images (`local/*`, `*-ab:*`, `pr*-A/B`) once the PR or investigation they serve is done. Don't keep them "just in case"; keep the build recipe instead.

Backstop for anything left behind, including enclaves Nico started: a STOPPED enclave created more than ~8 hours ago is safe to remove. Never remove a RUNNING enclave, or a young one you don't own, without asking.

Docker-wide pruning (`docker builder prune`, `docker image prune -a`) only with Nico's explicit OK for that run; `docker system/volume/network prune` never (mainnet/validator services share the host).

Even with that OK, keep `openclaw-sandbox:*` images. Only short-lived mail_reader runs use them, so they look unused, and losing them breaks security-report intake: the 12-27 `image prune -a` removed `openclaw-sandbox:trixie-slim` and the uid 23-25 forwards failed on 12-28. Prune per tag with `docker rmi` and leave those images out. Afterwards, check that `openclaw sandbox explain --agent mail_reader` still works; if the image is gone, rebuild it with the openclaw package's `scripts/sandbox-image-build.sh`.
