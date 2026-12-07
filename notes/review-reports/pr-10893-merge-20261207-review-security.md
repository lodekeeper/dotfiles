# PR #10893 merge security review

Reviewer: review-security
Reviewed commit: f0caea482025953bb57d674533879ac8dce91c15
Feature parent: 7697ac292a461e85e6010137514466aade504fb4
Upstream parent: fef99864eeec222c34b79257b75f7ee2618080b7
Comparison head: 59a88c9f57881b6c52375e6591ab22b8724ea0dc (#10853)

## Verdict

No security vulnerabilities identified. No blocking security or payload-integrity regression found in the merge resolution.

## Scope and evidence

Read the checkout instructions, security persona, merge-resolution/source diffs, and all supplied discussion surfaces: eight issue comments, three inline comments, four reviews. Actionable findings were restricted to the nine paths in `changed-files.txt`.

- **Native input contract:** `packages/builder/src/services/executionPayloadBid.ts:60` supplies `ForkSeq[fork]`, that fork's serialized execution payload, the actual parent beacon root, and the same fork's serialized execution requests. These are the same four inputs used by the beacon-node block-hash wrapper and envelope validation. The native binding validates the fork and 32-byte parent-root length and throws on invalid serialization; an error prevents bid creation rather than permitting signing.
- **Commitment consistency:** the hash check uses `input.parentBlockRoot`, which is also placed in the bid, and the payload's execution requests, whose root is committed in the bid (`executionPayloadBid.ts:125`, `:136`, `:146`). The reported payload hash must equal the recomputation before a bid returns. There is no cache keyed only by an attacker-advertised block hash. Source tests retain distinct payload-body, parent-root and execution-request mutation cases; this reviewer did not execute them.
- **Sanity checks remain:** safe bid value, existing gas/slot/hash guards, expected `prevRandao`, exact timestamp, complete withdrawals equality and rejection of empty transactions all precede successful bid creation. The native check does not replace these checks.
- **Cancellation and timing:** direct comparison confirms `bidder.ts` and `payloadOrchestrator.ts` are byte-identical to #10853 head `59a88c9`. This preserves cancellation and pending-variant eviction before deduplication/cutoff, generation-identity guards, per-job abort propagation and replacement-safe cleanup, retained signed payloads, and the head/post-retrieval cutoff guards. No cancellation or late-bidding logic was lost in this conflict resolution.
- **Heze:** inclusion-list bit removal follows intentional upstream FOCIL removal. Heze uses the common checked bid path, retaining fork-specific payload/request serialization. The resolution does not introduce a new external-input or signing interface.

## Review boundary

This verifies execution-payload integrity and commitment consistency, not execution validity or revenue. The latest Nico discussion explicitly keeps the integrity check and treats separating reusable validation from construction as nonblocking performance/integration advice for the current one-bid path; it is not raised as a defect here.

Source inspection only. No tests, source edits, GitHub writes, or further agents. Parent owns runtime verification.
