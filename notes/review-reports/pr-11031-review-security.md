# Review Findings — review-security — 11031

Reviewer: review-security
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b
Generated at: 2027-01-02 02:46 UTC

Reviewer: review-security
Reviewed commit: d762d75ff2c81568c72f3adbdb8806266f19b78b

Scope: security review of the fork choice persistence and restore path (snapshot codec and store, validation and replay in `loadPersistedForkChoice`, the use-once and "proven" persistence gate, execution status on restore, checkpoint states carried over from the last run, orphan sweep, fcU catch-up throttle, queue changes). No Critical, High or Medium issues. I found two Low issues, both in how the restore trusts data from before the restart.

## Findings

### 1. Restore drops the EL's INVALID verdicts, so branches the EL already rejected can be the head again and blocks built on them pass gossip
- **File:Line:** `packages/fork-choice/src/protoArray/protoArray.ts:219-221` (`ProtoArray.fromSnapshot`). Related: `packages/beacon-node/src/chain/chain.ts:758` (the only re-check of the restored head)
- **Vulnerability:** a validation rule is lost across restarts (CWE-693, Protection Mechanism Failure)
- **Severity:** Low (review: should-fix)
- **Evidence:**
  - `fromSnapshot` turns every post-merge node into `Syncing`, including nodes that were `Invalid` in the snapshot. Three checks stop applying to blocks the EL already rejected:
    - the gossip IGNORE for an invalid parent (`chain/validation/block.ts:143`, `PARENT_EXECUTION_INVALID`, the optimistic-sync rule for INVALIDATED parents)
    - the import rejection (`verifyBlocksSanityChecks.ts:132`)
    - the rule that keeps Invalid nodes out of head selection
  - The PR's own test `fork-choice/test/unit/snapshot/snapshot.test.ts:124` ("lets the execution engine judge every block again") asserts that the restored head is the invalidated block D, because D has the most votes.
  - The restored head is judged again only by the single fcU in `chain.init()`. `ForkChoiceExecutionEngine.applyForkchoiceUpdatedResult` acts on VALID and INVALID only. If the EL restarted too (the usual upgrade case), it no longer knows D's payload, since ELs keep invalid payloads in memory only. It then answers SYNCING, and the head stays optimistic. The head is unchanged, so no new fcU is sent: `notifyHeadToExecutionEngine` runs only on a head or finality change, for a local proposer's payload prep, or while catching up in range sync.
- **Attack / scenario:** an invalid-payload branch D ends up with the most restored weight. This needs an EL-bug split where the majority of validators run the buggy EL, or an attacker's votes on D while honest votes are split across siblings. The node and its EL restart, and the restore picks D as head:
  - D stays optimistic, so the node's validators stop attesting and proposing (`notOnOptimisticBlockRoot`). This lasts until the votes shift or a descendant of D reaches `newPayload`.
  - In the EL-bug case this silences exactly the minority-correct validators that keep the valid chain alive.
  - Meanwhile, gossip blocks extending D pass validation, are relayed and are sent to the EL again.
  - Without persistence, D's blocks would be imported again through `newPayload` and rejected immediately.
- **Mitigation:**
  - At restore, drop the nodes that were `Invalid` in the snapshot, with their descendants. Set votes pointing at them to `NULL_VOTE_INDEX` and keep the slot. A wrong verdict then still does not outlive a faulty engine, because the branch can be synced and judged again through `newPayload`, as on a restart today. But it is not re-admitted without a verdict.
  - Alternatively, or in addition, keep sending fcU every slot while the restored head is `Syncing`.
  - Add a test where the EL answers SYNCING to the init fcU.

### 2. A checkpoint state read from disk becomes the head state with no state root check, and states kept from the last run are never checked on reload
- **File:Line:** `packages/beacon-node/src/chain/forkChoice/loadPersistedForkChoice.ts:365` (early return in `replayToHeadState`) and `:295` (`getUsablePersistedCheckpoints`). Related: `packages/beacon-node/src/chain/stateCache/persistentCheckpointsCache.ts:290-297` (reload)
- **Vulnerability:** data read from disk is trusted without an integrity check (CWE-345, Insufficient Verification of Data Authenticity)
- **Severity:** Low (review: should-fix)
- **Evidence:**
  - When the head is more than `MAX_EPOCH_TO_PROCESS` epochs past finality, `loadNewestHeadCheckpointState` loads the base state from the checkpoint datastore.
  - If that checkpoint is the head block's own checkpoint (head at the first slot of its epoch), `replayToHeadState` returns `base.state` as the head state without comparing it to `head.stateRoot`. The root check at `:397` runs only when at least one block is replayed.
  - `getUsablePersistedCheckpoints` accepts this case as confirmed (`slots.get(rootHex) === startSlot`) because "the verified state root of the checkpoint block covers its own post-state". But it never compares the bytes with that root.
  - The same applies to every state kept on disk by `init(keep)`. `getOrReload` computes `hashTreeRoot()` and then only logs it.
  - Before this PR, those files were wiped at every start. That was the safeguard added after the node got stuck in #7255.
- **Attack / scenario:** a peer cannot trigger this. It needs a checkpoint state file that is damaged on disk: bit rot, a datastore bug, or files left by a different version. `atomicWrite` covers torn writes only. Example: during long non-finality with a liveness stall, the head sits at an epoch-start slot and its checkpoint state has been persisted. If that file is damaged:
  - the node starts with a wrong head state
  - gossip validation rejects valid messages and penalizes honest peers
  - produced blocks are invalid
  - a kept state on another branch makes honest blocks on that branch fail with `INVALID_STATE_ROOT`

  The use-once rule means a second restart recovers the node.
- **Mitigation:**
  - In the early return, when the base came from disk, compare `base.state.hashTreeRoot()` with the head block's state root (the ancestor check guarantees the slots match). Reject with `replayFailed` on a mismatch.
  - For the other kept states, record the expected state root alongside the checkpoint (in the snapshot or a sidecar) and compare it on reload. Alternatively, keep only the states whose root can be checked.
  - Add a test with a head at an epoch-start slot whose persisted state has a wrong root.

## Checked, no issue found
- **Snapshot and file decoding:**
  - Counts are bounded by the remaining bytes (`Reader.length`), u64 values are limited to the safe-integer range, enums, parent order and vote indices are range-checked, and trailing bytes are rejected.
  - zstd output is capped at the declared length, which is at most 512 MiB.
  - The file has a CRC and magic bytes, and slot files are written atomically and alternately.
  - The inputs are local files. Anyone who can write the datadir can already replace the archived anchor state, so CRC-only integrity adds no new attack surface. One side effect: restored `equivocatingIndices` now carry over across restarts and are never pruned.
- **Replay trust:**
  - Blocks are replayed with signatures, proposer and payload checks turned off. They come only from snapshot nodes, which were fully imported before. `processBlockHeader` still checks parent links, and the final head state root (or per-block roots, from the anchor to finalized) catches any divergence.
  - Nothing writes to `db.block` before full verification: `importBlock` pushes only `FullyVerifiedBlock`s.
- **Use-once and the "proven" gate:**
  - Snapshots are cleared before they are validated.
  - A restored node persists again only after finality passes the snapshot's unrealized finalized epoch and the head is EL-Valid.
  - Failed or timed-out hot DB writes stop persistence (`hotDbWritePoisoned`).
  - A snapshot that references deleted or missing blocks is rejected and the node falls back to the anchor.
- **Validators on a restored head:** the head is `Syncing` until the EL answers, so attestation data, block production and the VC's sync committee messages all refuse optimistic heads. Invalidation still never goes past the justified node.
- **Orphan cleanup:** `sweepUnknownHotBlocks` only deletes blocks below the finalized slot that fork choice does not know. Canonical blocks are recognized through the parent chain or the archive's parent index and are migrated, not deleted. No peer-controlled input decides what gets deleted.
- **fcU once per epoch while catching up:** this only applies to EL-Valid heads during range sync. Finality changes bypass it, and the epoch tick sends the latest head. No validation or proposal depends on the skipped fcUs.
- **`JobItemQueue`:** no production `JobItemQueue` is LIFO, and every caller of the two write queues whose jobs `dropAllJobs` now rejects handles the rejection, so this adds no unhandled-rejection crash risk.
- **Resources:** replay length is bounded (at most 5 epochs from the base, at most 2048 blocks from the anchor). Kept checkpoint states follow the normal pruning policy. Draining writes is bounded by `withTimeout`.
- **API:** no new REST or keymanager endpoints.

Note, not a finding: with `--forceCheckpointSync`, an anchor at the same finalized checkpoint as the snapshot, or an older one on the same chain, still restores the persisted head. Only `--chain.ignorePersistedForkChoice` forces a fresh unfinalized view. It is worth documenting next to that flag, or treating a forced checkpoint anchor as a fresh start in `node/nodejs.ts:243`.
