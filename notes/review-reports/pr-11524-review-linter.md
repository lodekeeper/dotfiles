# Review Findings — review-linter — 11524

Reviewer: review-linter
Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748
Generated at: 2026-12-29 11:29 UTC

# PR #11524 Style review (review-linter)

Reviewer: review-linter
Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748

Scope: `src/fork_choice/store.zig`, `src/fork_choice/store_test.zig`. Read validateOnAttestation, validatePrunedVote, onAttestationData, internVote, prune and rememberPruned in full. No contradicting comments, `any`, naming or error-code deviations found. All new errors reuse the existing `error.*` set, and no logging is added. Remaining findings are comment-only.

## Findings

1. **src/fork_choice/store_test.zig:335** (suggestion)
   - Convention: AGENTS.md#comments. Zero comments by default, and none that walk through a scenario.
   - Deviation: `// Finalizing 0x40, imported after 0x20, forgets 0x20 and remembers 0x50.` narrates the next four statements. The `forgotten` and `remembered` variable names and the assertions already say this.
   - Suggestion: delete it.

2. **src/fork_choice/store_test.zig:330** (suggestion)
   - Convention: same as above. Keep a comment only for non-obvious rationale.
   - Deviation: `// 0x10 was imported before the finalized block, as proto-array forgets it at the prune.` The rule it states ("only blocks imported after the finalized block are remembered") is already documented on `PrunedBlock`. The "as proto-array forgets it" wording is also loose, because TS prunes it rather than the node forgetting it.
   - Suggestion: delete it, or shorten to `// Imported before the finalized block, so not remembered.`

3. **src/fork_choice/store.zig:267** (suggestion)
   - Convention: do not restate what the code does.
   - Deviation: `// The new index of the next live block is the number of live blocks before it.` restates the `remap[...]` lookup on the next lines. The meaning of `kept_before` is already in the `PrunedBlock` field doc (line 141).
   - Suggestion: delete it.

4. **src/fork_choice/store.zig:254-255** (suggestion)
   - Convention: comments are 1-2 lines and carry a precondition or an ordering that matters.
   - Deviation: the doc comment is a three-line narration of the function body. Only the last sentence ("Only the first step allocates") carries information the code cannot, because the later `putAssumeCapacity` relies on it.
   - Suggestion: reduce to `/// Must run before \`prune\` drops blocks. Only \`ensureUnusedCapacity\` can fail; the later \`putAssumeCapacity\` calls depend on it.`

5. **src/fork_choice/store.zig:1327** (nit)
   - Convention: private helpers in this file mostly carry no doc comment, or carry one that adds a reason.
   - Deviation: `/// \`validateOnAttestation\` for a vote on a block in \`pruned_blocks\`.` restates the function name and its only call site.
   - Suggestion: drop it, or say why the checks are reduced, e.g. `/// Same checks as the live-block path, using the stored slot/target since the block is gone.`

6. **src/fork_choice/store.zig:1977** (nit)
   - Convention: block counts and indices use the `BlockIndex` alias in this module (`kept: BlockIndex`, `kept_before: BlockIndex`).
   - Deviation: `var dropped: u32` is a literal type. `ensureUnusedCapacity` takes `u32`, so it compiles either way, but the surrounding signature uses the alias.
   - Suggestion: leave as is, or use `BlockIndex` for consistency. Not blocking.

## Checked, no deviation
- Name `kept_before` is consistent with the existing `kept` and `kept_payloads` locals in `prune`.
- The new test name is long but matches neighbouring test names.
- Double quotes, `.js` imports and named exports are unaffected, and the diff adds no imports.
- The new error paths reuse the existing typed errors (`UnknownAttestationBlock`, `UnknownAttestationTarget` and so on), matching the surrounding code.
