# Review Findings — review-devils-advocate — 11196

Reviewer: review-devils-advocate
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1
Generated at: 2026-12-17 16:28 UTC

## Devil's Advocate Review

### Overall Assessment
The core approach is right. Seeding fork choice with real blocks read from the anchor state's `block_roots` is the fix the issue asked for. It removes the classic stall (`JUSTIFIED_NODE_UNKNOWN`) seen in the PR's Kurtosis run, so the change is needed. Two things are questionable. First, the window is cut to the smallest one that dependent roots need, when "every block back to the finalized block" would be simpler and would fix every reader of fork choice, not just dependent roots. Second, classic and native still build ancestor nodes with different shapes, and the Gloas path in classic is untested.

### Objections

#### 1. Load every block back to the finalized block instead of the smallest window dependent roots need (should-fix)
**Where:** `packages/beacon-node/src/chain/forkChoice/index.ts:607` `function getLowestAnchorAncestorSlot(...)`, and the windows it drives at `:337` (native) and `:514` (classic). The bound also feeds `src/fork_choice/store.zig:356` `MAX_ANCHOR_ANCESTORS = 6 * preset.SLOTS_PER_EPOCH + 2` and the doc in `bindings/src/fork-choice.d.ts`.

**Challenge:** The real problem is that after an unfinalized boot, fork choice does not hold the canonical chain since finality. Wrong dependent roots are one symptom of that. The PR fixes only that symptom. It keeps a gap between the justified (or finalized) placeholder and `getLowestAnchorAncestorSlot`, and links the justified block straight to the first block of the window. The gap only appears when the justified block is more than about 3 epochs before the anchor, which means long non-finality. That is exactly when `--lastPersistedCheckpointState` gets used.

**Evidence:**
- **The PR's own tests show wrong answers in the gap.** The case "finalized and justified before the earliest finalizable checkpoint's dependent root" expects ancestors `[64, 96, ...range(127, 258)]` and sets `resolvedFromSlot: 127` (`checkpointSync.test.ts:369`) to skip assertions below that slot. In this case the justified block at 96 has `parentRoot` = the finalized root (64), so `getDependentRoot(justified, current)` returns root(64) instead of root(95). The PR argues nobody asks for those roots. That is true for `getDependentRoot` today, but other readers of fork choice do walk the gap:
- **Archiving:** at the first finalization after boot, `archiveBlocks` migrates only `getAllAncestorAndNonAncestorBlocksDefaultStatus(newFinalized)`. Blocks in the gap (slots 65–95 and 97–126 above) are never moved from the hot DB to `blockArchive`. They are also never deleted: the hot-block sweep in `db.pruneHotDb()` is commented out ("TODO: Enable once it's deemed safe").
  - Result: permanent holes in the archive.
  - Finalized `BeaconBlocksByRange` serves straight from `blockArchive`, so syncing peers get non-linear ranges.
  - This matters for `--lastPersistedCheckpointState`, which restarts on the same DB, so the hot DB still has those blocks.
- **Unfinalized `BeaconBlocksByRange`** (`beaconBlocksByRange.ts:67`) serves from `forkChoice.getAllAncestorBlocks(head)`. Until finalization it skips the gap blocks even though the hot DB has them.
- **Lookups by slot:** `getCanonicalBlockAtSlot(slot)` returns `null` for a gap slot, so the REST API 404s on canonical blocks there. `getCanonicalBlockClosestLteSlot` returns the justified placeholder instead.
- **Coupling to finality rules:** the window depends on a chain of reasoning about FFG finality: the 3-epoch bound below, "the state's next epoch transition processes its own epoch", skipped checkpoint slots and dependent-root arithmetic. That bound sets a Zig constant, a `.d.ts` contract and about 7 of the 11 table cases. The bound itself matches the spec (phase0 `weigh_justification_and_finalization`: `if all(bits[1:4]) and old_previous_justified_checkpoint.epoch + 3 == current_epoch: state.finalized_checkpoint = old_previous_justified_checkpoint`). But it is one more thing to re-check whenever finality rules change.

**Counter-proposal:** Make the invariant "fork choice holds every canonical block the anchor state can name since the finalized block":
- Start both loops at `Math.max(anchorFinalizedBlock.slot + 1, state.slot - SLOTS_PER_HISTORICAL_ROOT)` and delete `getLowestAnchorAncestorSlot`, about 10 lines.
- Keep the justified and head-parent candidates for when they fall outside `block_roots`.
- Set `MAX_ANCHOR_ANCESTORS = SLOTS_PER_HISTORICAL_ROOT + 2`. Zig only bound-checks it; `blocks` is a growable list.
- In native, replace `unfinalizedAncestors.some(...)` (`index.ts:343`) with a `Set`, so the check doesn't become O(n²) at 8k entries.
- Most table cases collapse to `range(finalized, anchor)`, and `resolvedFromSlot` is only needed when the finalized block is outside `block_roots`.

**Cost:** When the finalized block is within about 3 epochs (the Kurtosis case), the node set is identical to the PR's, because the window already starts at `finalizedSlot + 1`. In long non-finality it is at most 8,194 dummy nodes (16k proto nodes for a Gloas anchor). That is fewer than a node that never restarted already holds in the same incident, and the first archive run then does the same work it would have done without the restart.

**Impact if ignored:** Dependent roots are fixed, but during the long non-finality incidents this flag exists for, every boot still leaves permanent `blockArchive` holes and leaked hot-DB blocks between the old finalized block and A-3. Until finality, it also serves short by-range responses and 404s on canonical slots. Someone will need another PR to close the gap anyway.

#### 2. Classic and native build the same roots but differently shaped nodes, and the Gloas case is untested (should-fix)
**Where:** `packages/beacon-node/src/chain/forkChoice/index.ts:527` (`...headBlock,` in the classic ancestor loop) and `:496-497` (`finalizedBlock = {...headBlock, ...}`), compared with native `:345` (`const isGloas = config.getForkSeq(slot) >= ForkSeq.gloas`) and `:362`. Tests: `checkpointSync.test.ts:30` `const config = getConfig(ForkName.phase0)`.

**Challenge:** The issue asks to "check that classic and native build the same set of nodes". They build the same roots, slots, parents and targets, so dependent roots agree. They do not build the same nodes, and the classic Gloas path works only through an undocumented invariant. The PR copies that clone pattern from 3 placeholders to up to 6 epochs of nodes, with no test for it.

**Evidence (from tracing `protoArray.ts`):**
- **Post-Gloas anchor in classic:** every ancestor, including ones at pre-Gloas slots when the anchor is within about 6 epochs of the fork, inherits the head's `parentBlockHash = executionPayloadBlockHash = toRootHex(latestBlockHash)`. So `isGloasBlock()` is true for all of them, and each gets a PENDING node, an EMPTY node and 3 PTC bitvectors.
- **Linking works by coincidence, not design.** In `onBlock`, the parent is Gloas, so `getParentPayloadStatus` calls `getBlockHexAndBlockHash(parentRoot, latestBlockHash)`. FULL is undefined. The parent's EMPTY node has `executionPayloadBlockHash === latestBlockHash`, which matches. So every ancestor, and the head, links to `parent.EMPTY`. The chain is linear: no throw, no orphan. That holds only because every node carries the same hash.
- **Classic cannot reuse native's honest shape.** A Gloas ancestor with `parentBlockHash: ZERO` and a parent whose EMPTY hash is `null` makes `getParentPayloadStatus` throw `UNKNOWN_PARENT_BLOCK` at init.
- **Native shape:** ancestors use the fork of their own slot. Pre-Gloas ones are FULL-only. Gloas ones link explicitly through `anchorLinkStatus` (`.empty`, or `.pending` across the fork). They carry `executionPayloadBlockHash: null`, `PreMerge`, `timeliness: false` and `proposerIndex: 0`. Classic carries `Syncing`, the anchor's hash, `timeliness: true` and the anchor's proposer.
- **What reaches the EL:** `getFinalizedExecutionBlockHash` and the fallback in `getSafeExecutionBlockHash` read the finalized node. In classic that is the anchor's EL hash: its own payload hash before Gloas, `latestBlockHash` after. So until the first real finalization, classic tells the EL a non-finalized block is finalized and safe. Native sends zero. This predates the PR (unstable's `finalizedBlock` was also `{...headBlock}`), but the PR rewrites that literal and keeps the clone.
- **No test covers any of this.** Every new case uses a phase0 config, and the Kurtosis run was Fulu.

**Counter-proposal:**
1. Add a Gloas case to the `describe.each` that runs both backends: `GLOAS_FORK_EPOCH` inside the window, finalized block before the fork, anchor 2–3 epochs after it. Assert that init doesn't throw, that both backends return identical `forwarditerateAncestorBlocks()` roots and slots, and that `getDependentRoot` resolves.
2. Match classic's shape to native's per slot. In the classic loop and `finalizedBlock`, set `parentBlockHash` and `payloadStatus` from `config.getForkSeq(slot) >= ForkSeq.gloas`, as native does at `:345/:362`. Pre-Gloas parents link by root only. The first Gloas ancestor takes the existing fork-transition branch to `parent.FULL`. Keep the shared hash only on Gloas-slot ancestors, and add a one-line comment saying it is what the EMPTY link relies on.
3. Move the candidate collection into one helper used by both paths (justified, head parent, window, sort, dedupe; about 20 lines duplicated today), so classic and native agree by construction rather than by review.

The fcU finalized/safe hash is a separate, older issue and is best left to a follow-up.

**Impact if ignored:** Post-Gloas, two fork-choice backends behave differently after an unfinalized boot, and nothing tests it. The first refactor that gives classic ancestors honest payload data (null or zero hash) will make init throw `UNKNOWN_PARENT_BLOCK` for every post-Gloas anchor.

### Categories with no findings
- **Necessity:** none. The PR is needed: unstable's classic backend stalls and loses peers after an unfinalized boot, which is worse than the "low priority" in #11110.
- **Spec interpretation:** none. The 3-epoch finalization bound matches spec `weigh_justification_and_finalization`, and `isInBlockRoots` matches `get_block_root_at_slot`.
- **Cross-client precedent:** none that applies. Other clients only start from a spec `get_forkchoice_store` anchor (justified and finalized). Booting from an unfinalized anchor is specific to Lodestar, and swapping to the spec anchor would make the node report finality the network has not reached.
- **Gloas linking (requested angle):** classic's dense chain links correctly; it does not throw or orphan. Classic differs from native in node shape only, as described in objection 2.

### Verdict
RECONSIDER: dense ancestors are the right approach. The open choice is the lower bound: start at the finalized block, limited by how far back `block_roots` goes, rather than at a window derived from finality rules. Also add a Gloas test covering both backends.
