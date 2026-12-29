# Review Findings — review-devils-advocate — 11522

Reviewer: review-devils-advocate
Reviewed commit: 397a9ae56e6ac322d3becc07cab5094344f12b28
Generated at: 2026-12-29 10:57 UTC

## Devil's Advocate Review

Reviewer: review-devils-advocate
Reviewed commit: 397a9ae56e6ac322d3becc07cab5094344f12b28

### Overall Assessment
Sound. The 2-line `else` branch is the cheapest correct way to apply the spec rule inside the Store. I looked for simpler or cheaper options and found none worth the switch.

### Objections
No findings.

### What I challenged and why it holds

1. **Necessity (code that production never reaches).** The new branch is dead in production today. The only `.syncing` caller is the NAPI binding (`bindings/napi/ForkChoice.zig:495`), and `NativeForkChoice.onExecutionPayload` rejects an invalid pending node before it calls the Store. The spec runner (`test/spec/runner/fork_choice.zig:602`) passes only `.valid`. Even without the wrapper, the visible damage is small. The block's pending node already derives `.invalid` (`head.zig` compute: `exec[pending] = base`), so the subtree is already non-viable and head selection is unchanged. What leaks is a stray payload row, `isPayloadVerified() == true` (store.zig:1802), and index-1 votes being accepted for a block that is already non-viable (store.zig:1299). Still, the fix is 18 lines, 16 of them test. It makes the Store's doc contract at store.zig:1520-1522 true and matches the block path (store.zig:1144) and the `.valid` envelope path. Worth landing.

2. **Simpler alternative: reuse the head cache like `importBlock` does (store.zig:1144).** `head_mod.execution(self, parent_node) == .invalid` is O(1), but only on a clean cache. `importBlock` gets a clean cache for free because it calls `getHead()` first. The envelope path does not: after a block import (`appendBlockAssumeCapacity` sets `dirty`), `ensureComputed` would run a full O(3n) recompute just for this check. That costs more than the walk. `payloadChainStatus` (store.zig:1778) also misses: it walks the block chain all the way to the anchor and never stops early at a `.valid` payload. `validWalk` follows payload parents, stops at the first `.valid`/`.pre_merge`, and checks `root_base_status` itself (covering `parent_payload == NO_PAYLOAD`). It is the right primitive, and the `.valid` branch already uses it through `markChainValid`.

3. **Root cause: should invalidation be eager instead?** The check needs a walk only because `onPayloadInvalid` marks just the run from start to LVH and leaves descendants to be derived. Prysm does it the other way. `setOptimisticToInvalid` -> `removeNode` -> `removeNodeAndChildren` (`beacon-chain/forkchoice/doubly-linked-tree/optimistic_sync.go`) deletes the invalid subtree, so a later `InsertPayload` fails with "cannot insert full node without an empty one" (`gloas.go:470`). That gives an O(1) check, but it means rewriting the Store's lazy invalidation model and the head cache that depends on it. That is out of proportion for this PR, and the lazy model is a deliberate Store design, not a symptom.

4. **Spec interpretation.** specs/gloas/optimistic-sync.md (at dbc6c68e3), "How to optimistically import payloads": "The payload the block builds on, `bid.parent_block_hash`, MUST NOT be `INVALIDATED`." Combined with "When a payload transitions from `NOT_VALIDATED` -> `INVALIDATED`, all *descendant* payloads MUST also transition", INVALIDATED here means the derived chain status, not just the parent row's own status. The walk checks exactly that. `nearestPayload(parent_node)` resolves an empty parent node to the payload `bid.parent_block_hash` names, so the test's 0x51 case (empty node of 0x30, built on 0x20) is correctly accepted.

5. **Cost during long optimistic sync.** This is the real cost. A `.syncing` walk never writes, so unlike `markChainValid` its cost does not amortize. While the EL returns SYNCING for everything and `root_base_status == .syncing`, each envelope walks every unfinalized payload down to `NO_PAYLOAD`: O(k) per envelope, O(k^2/2) over the sync. With k = 10,000 (about 33h of non-finality), that is about 10k two-column reads per envelope, tens of µs. Each envelope already pays more. The wrapper calls `refreshExecutionStatuses()` -> `executionStatuses()` (`bindings/napi/ForkChoice.zig:597`), which runs `ensureComputed` on a cache the envelope just dirtied, so a full O(3n) recompute. It then loops over all `this.nodes` in JS, then `updateHead()`. Block import also recomputes O(n) through `getHead()`. The walk adds a small linear term and does not change the complexity class. No action needed.

6. **Fork-forward / spec churn.** No per-fork branching is added. The branch sits behind the existing `.lt(.gloas)` guard and reuses fork-agnostic payload-chain helpers. Heze has its own optimistic-sync.md, but this rule's wording comes from Gloas, and the code does not depend on any detail that is under discussion.

### Verdict
SOUND - no fundamental issues
