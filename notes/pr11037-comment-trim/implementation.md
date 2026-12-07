# #11037 follow-up implementation

## Handoff

- Worktree: `/home/openclaw/lodestar-fc-comment-trim`
- Branch: `docs/trim-fork-choice-comments`
- Baseline HEAD: `5668102535059d7c037a72f79980565d724ef8bd`
- Sole source writer: native design/implementation child.
- Source edits complete. Parent owns independent review, formal token comparison, formatter/tidy,
  targeted tests, lint, commits and GitHub actions. No source changes are staged or committed.
- Design/retention consult: `design-advisor.md` in this directory.

## Changes

Nine original-scope files changed:

1. `bindings/napi/ForkChoice.zig`
2. `bindings/src/fork-choice.d.ts`
3. `src/fork_choice/distinct_votes.zig`
4. `src/fork_choice/fast_confirmation.zig`
5. `src/fork_choice/head.zig`
6. `src/fork_choice/proposer_head.zig`
7. `src/fork_choice/root.zig`
8. `src/fork_choice/store.zig`
9. `src/fork_choice/store_test.zig`

`bindings/src/fork-choice.js` was deliberately left unchanged. Its existing comments are already
concise and include the important weak-callback lifetime rationale and public enum/sentinel docs.

All six large headers are now compact module invariant/algorithm descriptions. All worked tables,
concrete slot/weight/fork stories, the TS scan-count anecdote, and operation walkthroughs were
removed. In particular, the incorrect Electra-to-Gloas illustrative fork boundary was deleted,
not replaced with another tutorial. Redundant function-name labels, mechanical step lists and
section dividers were trimmed; useful non-obvious spec mappings remain.

## What remains and why

- Store: parent-before-child layout, node-id encoding and pre-Gloas pending-only convention;
  shared per-payload verdicts and derived node statuses; queueing/pruning deviations; sentinel
  meanings; root-base status; caller-owned verified states and attestations; PTC-position semantics;
  checkpoint/ancestor requirements; transactional loading and ownership; invalidation protections.
- Distinct votes: interned layout, id-zero meaning, slot retention through prune, compaction updating
  all supplied id lists, failure atomicity and duplicate-key behavior after remapping.
- Head: incremental versus recount model, array index domains, unboosted attestation scores,
  current-balance ordering, up-to-date cache requirements and execution-status availability after
  InvalidJustifiedPayload. Existing edge-case comments are preserved.
- Fast confirmation: per-run cached inputs, committee prefix-sum interval and shuffling constraints,
  active/slashed distinctions and once-per-slot/no-same-slot-retry/finalized-fallback requirements.
- Binding: native heap/callback lifetime and reentrancy, array-index bounds and getter/buffer-detach
  ordering; substantive public `.d.ts` units, encoded indices, error/sentinel/default semantics,
  verified-input requirements, constructor constraints and remapping behavior.
- Tests: kept rationale for incremental/recount comparisons, pruned-vote ids, Gloas empty links,
  justified pending nodes, queued-validator growth and finality-stall compaction. Removed only
  narration already evident from adjacent calls/assertions. No test names, inputs or assertions changed.

## Comment-only semantic corrections

1. Node status is derived/cached, not literally never stored: `head.Cache.execution` caches it.
   Per-payload engine verdicts remain the authoritative stored status.
2. FCR permits `.valid` and `.pre_merge`, rejecting `.syncing`/`.invalid`; removed the misleading
   requirement that every confirmed chain must literally have status `VALID`.
3. Proposer `decide` does not tick the clock but may compute the cache. Removed the unchanged-cache
   promise; kept explicit-time and first-keep-reason contracts.
4. The `.from_block` unknown-LVH fallback concerns the first payload of the selected node's chain,
   which can be a parent block's payload for Gloas empty nodes, not always the selected block's own.
5. Preserved #11037's corrected binding semantics: `voteCount` means latest-message array length,
   not number of actual voters; invalidation starts at the node identified by root plus starting
   payload hash, not any chain containing that hash. Public docs retain the distinct block-index
   versus node-id return meanings despite both being JavaScript numbers.
6. Constructor docs distinguish omitted `unfinalizedAncestors` from a provided array, and retain
   required checkpoints plus extra checkpoint coverage needed for future justification.

## Checks performed by writer

- `git diff --check`: exit 0 before final one-line public-doc tightening; only comment text changed
  in that tightening. Parent should rerun on the final tree.
- Read-only diff self-review: every changed nonempty line starts with a comment delimiter or JSDoc
  continuation; changed files are a subset of `changed-files-original.txt`.
- No compiler/scanner-token comparison, build, formatter, tidy, runtime tests or lint executed by
  writer. These are pending parent validation, not passing claims.
- No dependency installs, fixture generation/downloads, source declarations, executable logic,
  type signatures, tool directives, git staging/commits/pushes, PR actions or BACKLOG edits made.
