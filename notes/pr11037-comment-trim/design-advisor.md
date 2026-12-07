# #11037 comment trim: design/editorial consult

## Scope and verdict

Source inspected at `5668102535059d7c037a72f79980565d724ef8bd` on
`docs/trim-fork-choice-comments`, following merged documentation rewrite
`fef99864eeec222c34b79257b75f7ee2618080b7`.

Proceed with a selective trim, not a revert. Preserve comments that carry a hidden contract,
consensus constraint, storage/layout invariant, or regression-prevention rationale. Remove
worked examples, ASCII tables, dated performance anecdotes, TS comparisons and mechanical
step lists. Pure `Spec foo_bar` labels are dispensable where the function name already makes
the mapping obvious; retain pinned spec references once per self-contained module and mappings
that are otherwise non-obvious. Existing public API contracts should remain usable.

No executable tokens, declarations, signatures, exports, test names or test logic should change.
It is fine if a file from the original PR ends up unchanged in this follow-up. Do not invent
edits just to touch all ten original files.

## Per-file retention map

### `src/fork_choice/root.zig`

- Keep a compact module summary: LMD-GHOST/FFG, fast confirmation, pinned spec revision, and
  caller-owned states supplied through handlers/`StateProvider`.
- Remove the camelCase naming explanation. This is obvious from function names and not a
  correctness constraint. Target about 4-6 module-doc lines.

### `src/fork_choice/store.zig`

- Compress the module header to its durable model: parent-before-child block indices, stable
  until prune; three node ids `block * 3 + status` and pre-Gloas pending-only nodes; per-payload
  engine verdicts shared by blocks delivering the same payload; node execution status derived
  from the worst verdict in its payload chain. State ownership can live here or in `root.zig`,
  without repeating a long explanation. Target about 12-18 lines, not a tutorial.
- Remove all block/payload/operation/verdict tables, concrete fork-boundary examples and
  proto-array comparisons. Preserve the relevant deviations from the spec as short owner-local
  contracts, especially queued own-slot attestations and pruning, rather than a second header
  essay. Preserve explicit unsupported spec behavior if still useful to callers.
- Preserve meaningful sentinel semantics (`NO_PAYLOAD`, `PRE_MERGE_PAYLOAD`), Gloas payload-chain
  membership, payload sharing, retained slot after vote block pruning, and `root_base_status`.
- Preserve API preconditions: validated post-state/indexed attestations/slashings; caller-owned
  signature and DA verification; PTC positions versus validators; unfinalized-anchor ancestry
  and realized/unrealized checkpoint constraints; prune invalidates caller-held block indices.
- Preserve transactional/ordering rationale where it prevents moving fallible work after writes,
  ownership-transfer comments, justified-payload protection during invalidation, and Gloas
  pending/empty nodes excluding their block's own payload.
- Collapse function docs that simply enumerate the adjacent body (notably `initAnchored`,
  `importBlock`, checkpoint updates, and prune). Keep their failure/ownership contracts, not
  the list of assignments and loops.
- Keep the non-obvious attestation replacement rule (target epoch before Gloas, slot from Gloas)
  and same-slot queue semantics. A pure 'applies queued votes' label is unnecessary.

### `src/fork_choice/distinct_votes.zig`

- Keep 5-8 module lines: validators share interned `LatestMessage` ids; id zero means no vote;
  per-entry supported nodes; prune/remap preserves slots; compaction must update every id list.
- Remove both tables, concrete validator/slot examples, and sections narrating operations.
- Keep `getOrInsert`'s supplied-node contract (used only for new entries), failure atomicity of
  compaction and why duplicate keys after remapping can retain separate ids. Retain the
  compaction-without-finality rationale once, not in both the module header and fields.
- Remove 'both passes are branch-free' and redundant constant/field narration.

### `src/fork_choice/head.zig`

- Keep a concise algorithm description: incremental direct vote weights, reverse topological
  accumulation, forward derivation of payload-chain execution status, viability filtering and
  separate proposer boost. State that cache arrays use node ids and applied votes use validators.
  This is a self-contained algorithm that merits roughly 8-12 lines, not a numbered walkthrough.
- Remove both numeric examples/tables, the historical TS scan counts/link, and comparisons to
  how the spec recursively computes the same result.
- Preserve incremental-weight maintenance preconditions (`remapVoteWeight` requires an up-to-date
  cache), meaning of applied votes/changed votes/metric, the current-balance subtraction ordering
  in `updateVoteWeights`, and why execution status remains readable after InvalidJustifiedPayload.
- Keep proposer boost separate from attestation scores and the justified-root fallback/leaf
  exception where not obvious from names. Delete mechanically restated loop directions or helper
  summaries already carried by clear code.

### `src/fork_choice/fast_confirmation.zig`

- Keep pinned spec reference and a compact algorithm/layout statement: per-run cached scores,
  committee weight prefix sums that count each active validator once, roots/checkpoints surviving
  prune, and a fixed head/input snapshot for each run. Target about 8-12 header lines.
- Remove worked committee tables and range examples. Keep `CommitteeWeights.weights[i]`'s interval
  definition and its previous-epoch-shuffling validity constraint next to that struct.
- Retain once-per-slot/after-past-votes ordering, no same-slot retry after failure, and finalized
  fallback on failure. These are hidden caller obligations, not narration.
- Keep full-epoch coverage rationale, active/slashed distinction in committee totals, and the
  ancestor-existence justification in support discount. Remove obvious spec-name labels and
  duplicate descriptions of adjacent helper bodies.
- Change/remove `committeeWeights`'s dangling 'as in the module doc example' reference when the
  example disappears. Suggested concise invariant: prefix sums by distance from `end_slot`,
  counting each active validator once (including slashed validators).

### `src/fork_choice/proposer_head.zig`

- This module is already small. Keep the module's Fulu shuffling-check distinction and `decide`
  semantics that differ from `getProposerHead`: explicit time argument without ticking; first
  keep reason; proposer-boost assertion represented as a keep reason.
- Remove pure predicate labels where the function name repeats them, and obvious enum/union
  descriptions. Do not expand this into a reorg tutorial.

### `bindings/napi/ForkChoice.zig`

- Replace the long module header with a short pointer to the `.d.ts` contract plus the native
  lifecycle constraints: heap-owned store, synchronous providers, weak callback references,
  reentrancy guard. The JS wrapper keeps callbacks alive. Avoid duplicating node-id layout in
  three files; the public declaration or store module should be its primary owner.
- Remove the operation/prune table, routine conversion/function narration and repeated `.d.ts`
  API docs. Keep native-specific ownership/allocation rationale, registry-index bounds and
  getters-before-slices buffer-detachment protection.
- Preserve non-obvious semantics if not already documented at their owner: anchor uses its block's
  fork, not advanced state's fork; PTC positions; onPayloadInvalid start-node selection; status
  array still available when head fails; encoding of PTC flags. Prefer one public contract plus
  a short pointer over two essays.

### `bindings/src/fork-choice.d.ts`

- Preserve public contracts that types cannot express: units, required verification, sentinel
  values, node-index layout/stability, callback timing/lifetime, anchor prerequisites and defaults,
  prune remapping/invalidation, `onFastConfirmation` ordering/no-retry if documented here.
- Preserve #11037's semantic corrections: `voteCount` is the latest-message array length, not
  number of actual voters; payload invalidation chooses the node identified by root plus starting
  payload hash, not any node whose chain merely contains the hash. Keep `executionStatuses`
  behavior under InvalidJustifiedPayload and latest-message `NO_NODE` after pruning.
- Trim 'creates the store', 'returns the block index' and other prose evident from signatures,
  and shorten bullet lists without removing distinct preconditions.

### `bindings/src/fork-choice.js`

- The weak callback lifetime comment explains the otherwise unnecessary-looking `#callbacks`
  retention and must stay. Keep exported constant/sentinel docs useful to JS consumers.
- There is little to trim here; leaving this file unchanged is reasonable. #11037 only split
  one sentence in its ExecutionStatus comment.

### `src/fork_choice/store_test.zig`

- Keep concise test rationale that explains an otherwise surprising setup or assertion: restoring
  incremental state after recount, comparing nodes rather than intern ids for pruned votes,
  staying on the incremental path, Gloas empty-link payload exclusion, justified pending-node
  semantics, and queued-validator-array growth.
- Remove obvious action narration and repeated numerical chain setup. Keep the existing corrected
  terminology ('distinct vote', 'supports', 'extends') rather than restoring old text.
- Tests are evidence fixtures, not a module tutorial; no renamed tests or new tests are needed.

## Source-backed semantic cautions

1. `store.zig`'s current 'A node's status is never stored' is too broad. Payload verdicts are
   authoritative, but `head.Cache.execution` stores the derived aggregate. Say 'node status is
   derived/cached from payload verdicts', not 'payload status is never stored'. The latter is false.
2. `proposer_head.decide` calls `head_mod.ensureComputed(store)` immediately. It does not tick or
   mutate store time, but may refresh the head cache; do not retain its claim that the cache stays
   unchanged.
3. `FastConfirmation.isOneConfirmed` permits `.pre_merge` as well as `.valid`. Existing 'not VALID'
   wording is imprecise. Prefer 'rejects syncing or invalid payload chains' or remove the redundant
   sentence. This is a comment correction, not a behavioral change.
4. For Gloas `.empty`, `onPayloadInvalid`'s first payload can belong to a parent block. Its
   unknown-LVH `.from_block` fallback means the first payload in the selected node's chain, not
   necessarily the selected block's own payload. Keep wording anchored to node selection/chain.
5. The removed store table labels the last pre-Gloas block `electra`; the real adjacent predecessor
   is Fulu. The workspace backlog records Nico's question and the correction. Delete the illustrative
   table as scoped, rather than replacing it with a new worked fork example. No independent error
   was proven in the arithmetic of the other removed examples; they are removed for density/drift,
   not because every example is wrong.

## Verification recommendation (not executed by this consult)

1. Against the recorded baseline, compare each changed file's non-comment lexical token kind and
   exact lexeme sequence. Use Zig tokenization (excluding doc/container comment tokens) and a proper
   JS/TS scanner with comments/trivia excluded. Preserve literal strings, including Zig multiline
   strings and JS regex/template contents; regex-only comment stripping is not trustworthy.
   Also assert the changed-file allowlist, no added/deleted files or executable/config changes,
   and `git diff --check`. Token identity is stronger evidence for this task than adding tests.
2. With the already-authorized Zig 0.17.1 and existing dependencies/data, run `zig fmt --check .`,
   `zig build test:tidy`, and `zig build test:fork_choice` from this worktree. The CI target spelling
   is confirmed in `.github/workflows/test.yml:459`. Set the existing shared `LODESTAR_TEST_DATA_DIR`
   for test commands. Do not download fixtures or run the broad spec matrix for comment-only edits.
3. Run required `pnpm lint` and `pnpm --filter @lodestar/native lint`. Because declarations' type
   tokens are unchanged, full monorepo typecheck/binding rebuild is not behaviorally informative;
   reconcile any stricter mandatory session instruction explicitly before omitting it. No broad
   unit/e2e suite or new regression tests are justified by a comments-only diff.
4. Retain exact commands, exits, logs and resulting head/diff. If setup is unavailable, state that
   blocker honestly rather than installing dependencies or claiming a target passed elsewhere.

Consult was read-only except this report. No source, git state, dependencies, tests or external
systems were modified.
