# Review Findings — review-linter — 11196

Reviewer: review-linter
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1
Generated at: 2026-12-17 16:29 UTC

# PR #11196 style review (review-linter)

Reviewer: review-linter
Reviewed commit: bf838ff095909ee07184d7d7014e3b357029e9c1

Scope: comment discipline plus Lodestar naming, error, logging and test conventions. Functional, security and architecture questions are out of scope. Line numbers are in the NEW files at the reviewed commit.

## Summary

- I counted 55 added full-line comment lines (`//`, `///`, `/** */`). No added line carries a trailing comment. This is lower than the "~98" in the task brief. I counted with `git diff -U0 origin/unstable...HEAD`.
  - `index.ts`: 28
  - `checkpointSync.test.ts`: 19
  - `nativeUnfinalizedAnchor.test.ts`: 3
  - `store.zig`: 3
  - `fork-choice.d.ts`: 2
- The PR is net-positive on comments. It deletes the 5-line "Ancestors of the anchor" block and the placeholder comments. Most test-data comments are the kind the rule allows (they explain an expected value the code cannot show).
- Comments that contradict the code: **1** (`index.ts:611`). Comments that are imprecise against the code: **1** (`index.ts:326-329`).
- Comments to shorten or delete: 9 (the nit findings below).
- No findings in these categories:
  - naming (apart from one semantic-naming nit)
  - `any` usage
  - imports
  - logging
  - metrics
  - `LodestarError` usage (plain `Error` matches the surrounding fork-choice code)
- Test loops carry assertion messages. I checked each `expect` inside `for` loops in `checkpointSync.test.ts`.

## Findings

### 1. should-fix — comment contradicts the code: `packages/beacon-node/src/chain/forkChoice/index.ts:611`

```ts
// The next finalized checkpoint is newer than the finalized block, whose dependent roots are populated in the fork choice constructor
```

- **Convention:** a kept comment states a fact the code can't show, and the fact must be true. nflaig flags these ("this does the opposite of what the comment says").
- **Deviation:** two parts are wrong.
  - Where: the `ForkChoice` constructor (`forkChoice.ts:180-214`) never touches `finalizedBlockDependentRoots`. The caller reads the roots with `getFinalizedBlock(...)` and passes them to the `ForkChoiceStore` constructor (`index.ts:265-267` native, `index.ts:432` classic).
  - Whether: `getFinalizedBlock` returns `dependentRoots: null` when the block roots do not reach back (`index.ts:586`), so they are not always populated.
- **Style:** the line is about 137 characters, while every other comment in the PR wraps at 120.
- **Suggestion:**
```ts
  // The next finalized checkpoint is newer than the finalized block, whose dependent roots the store already
  // holds (from getFinalizedBlock, null when the block roots do not reach back)
```

### 2. should-fix — over-long, restates the code, imprecise: `index.ts:326-329`

```ts
// Ancestors of the anchor known by root only: the finalized block, the justified block, and every
// block from getLowestAnchorAncestorSlot to the anchor's parent. A slot is the block's real slot,
// or an upper bound where the state's block roots do not reach back to it. Their payloads are
// unknown, so they carry none.
```

- **Convention:** 1-2 lines, only what the code can't say.
- **Deviation:**
  - Four lines. The first sentence restates the `candidates` array directly below it (`finalizedRoot`, `justifiedRoot`, `block.parentRoot` and the `for (slot…)` range).
  - It names `getLowestAnchorAncestorSlot`, so a rename makes it stale.
  - The upper-bound claim is imprecise. The justified block is always pushed with `computeStartSlotAtEpoch(justifiedCheckpoint.epoch)` (`index.ts:334`). If that checkpoint slot was skipped and the block's real slot is below the scanned range, it keeps the later slot even though the block roots do reach back.
  - The Zig contract on `AnchorAncestor` (`store.zig`) says it more accurately: "`slot` may be later than the block's real slot, never earlier".
- **Suggestion (replace all four lines):**
```ts
  // Known by root only: a slot may be later than the block's real slot, and no payload is known
```

### 3. nit — comment is fine, error message is stale: `index.ts:237-242`

```ts
// The store aliases no root to genesis. The finalized root is zero whenever the justified one is.
if (ssz.Root.equals(finalizedCheckpoint.root, ZERO_HASH)) {
  throw Error(`...of a chain that never justified a checkpoint: ...`);
```

- The comment is a legitimate invariant (why only the finalized root is checked), so keep it.
- The guard keys on the finalized root, and the invariant only goes one way: justified zero implies finalized zero. The new test at `checkpointSync.test.ts:~597-625` builds the other case, justified epoch 1 with a real root and finalized zero.
- On a chain that justified but never finalized past genesis (finality lag over `SLOTS_PER_HISTORICAL_ROOT`), the native path throws "never justified a checkpoint". That is wrong for that case.
- The message text is pre-existing, but the PR rewrote this guard.
- **Suggestion:**
  - Reword the message to "…of a chain that never finalized past genesis: …".
  - Optional: tighten the comment to `// The native store has no genesis alias for a zero root; finalized is zero whenever justified is`.

### 4. nit — delete: `index.ts:508` (classic path)

```ts
// the justified block, and every block from getLowestAnchorAncestorSlot to the head's parent
```

- It restates the two `candidates` entries and the `for` loop immediately below it. It is also a copy of the sentence in finding 2, and it names a helper.
- **Suggestion:**
```suggestion
```
- Keep `index.ts:520` (`// roots repeat over skipped slots: a block keeps the lowest slot it is known at`). It is the reason the sort and dedupe are correct, i.e. ordering-critical. Nit: native has it capitalised (`index.ts:340`) and classic does not.

### 5. nit — delete duplicate: `index.ts:530`

```ts
// dummy data, we're not able to regen state before headBlock
```

- The same sentence sits on `stateRoot: ZERO_HASH_HEX` at `index.ts:500`, about 30 lines above in the same function.
- The PR reduced three copies to two. One suffices.
- **Suggestion:** delete the one at 530.

### 6. nit — 3-sentence doc to 2 lines: `index.ts:551-555` (`withGenesisRoot`)

- The first sentence (zero root equals genesis, non-obvious) and the reason (first two epochs) are worth keeping.
- The last sentence ("The zero root is kept once the genesis block root has left…") restates the `isInBlockRoots` branch.
- "as a start from genesis does" is vague.
- **Suggestion:**
```ts
/**
 * A checkpoint the chain never moved off genesis has a zero root: use the genesis block root so getDependentRoot
 * resolves the first two epochs. It stays zero once that root has left the state's block roots.
 */
```

### 7. nit — doc restates the name and the wording is confusing: `index.ts:574-577` (`getFinalizedBlock`)

- "Read an unfinalized anchor state's finalized block from its block roots" is the function name.
- "the slot is the lowest one it is known at, an upper bound" reads as two different claims. Code check: `index.ts:583-585` gives either the checkpoint slot, or the lowest slot in the window.
- Only the second sentence carries information.
- **Suggestion:**
```ts
/**
 * Where the state's block roots do not reach back to the finalized block, its slot is an upper bound and its
 * parent and dependent roots are unknown.
 */
```
- **Naming (same function):** `getFinalizedBlock` returns `{slot, parentRoot, dependentRoots}`, not a block. It shadows the concept of `ForkChoice.getFinalizedBlock()`, which returns a `ProtoBlock`. The local `anchorFinalizedBlock` has the same problem.
  - Lodestar `get*` returns the thing it names.
  - Suggest `getAnchorFinalizedBlockInfo` (or `readFinalizedBlockFromState`) and `anchorFinalizedInfo`.
- Keep the inline comment at `index.ts:589`. It is accurate against `getDependentRoot` (`if (block.slot === beforeSlot) return block.parentRoot`) and explains why `parentRoot` is read at `slot - 1`.

### 8. nit — doc restates the ternary; the real reason is missing: `index.ts:595` (`getAncestorTargetRoot`)

```ts
/** A target slot outside the state's block roots falls back to the block itself */
```

- The ternary says exactly this. What the code can't say is why a self-target is safe.
- That reason is in `getDependentRoot`: `nextRoot = block.blockRoot === block.targetRoot ? block.parentRoot : block.targetRoot`. A self-target makes it walk through `parentRoot` instead of jumping to an unknown target.
- **Suggestion:**
```ts
/** Outside the block roots the target is unknown: a self target makes getDependentRoot walk via parentRoot instead */
```

### 9. nit — shorten: `src/fork_choice/store.zig:353-355` (`MAX_ANCHOR_ANCESTORS`)

```zig
/// The finalized block, the justified block and every block from the previous dependent root of
/// the earliest checkpoint the chain can finalize next, at most 3 epochs before the anchor state's
/// epoch, to the anchor's parent: at most 6 epochs of blocks.
```

- This is a public constant, so a doc is appropriate. It went from 2 to 3 lines.
- The "3 epochs before the anchor state's epoch" derivation is the spec rule already commented at `index.ts:608-609`.
- It also never says where `+ 2` comes from (it is the two leading finalized and justified blocks).
- **Suggestion:**
```zig
/// The finalized and justified blocks plus every block from the previous dependent root of the earliest
/// finalizable checkpoint to the anchor's parent: at most 6 epochs, hence `6 * SLOTS_PER_EPOCH + 2`.
```
- `bindings/src/fork-choice.d.ts:149-150` is correct and consistent with the Zig constant. No change.

### 10. nit — tests: `packages/beacon-node/test/unit/chain/forkChoice/checkpointSync.test.ts`

- **`:346`** `// The finalized block, then every block after it`. It restates `[128, ...range(129, 194)]`. The two cases above it have no such comment, and the cases below explain only what is special. Delete.
- **`:409-410`** two lines that use "epoch A-3". `A` is the issue's notation and is not defined anywhere in this test.
  ```ts
  // The finalized block keeps its checkpoint slot, then every block from the previous dependent root of the
  // checkpoint three epochs before the anchor's epoch
  ```
- **`:428`, `:451`** end with "…the slot after the finalized checkpoint's" / "…the justified checkpoint's", where "slot" is dropped. Make it "the finalized checkpoint slot" / "the justified checkpoint slot".
- **`:530`** `// The finalized block resolves from its own fields and the record read from the anchor state`. It sits above a loop over every block, including the anchor, so it reads as if only the finalized block is checked. Delete it, or move it to the finalized-block case.
- **`range` helper (`:22-24`)**: same name as `range(from, toInclusive)` in `packages/fork-choice/test/unit/forkChoice/forkChoice.test.ts:365`, but exclusive upper bound. Two helpers with different semantics are easy to misuse. Rename to `rangeExclusive`, or make it inclusive.

### 11. nit — `packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts:112`

```ts
// The finalized checkpoint is given the genesis block root, which is the anchor
```

- It narrates the two assertions that follow (`finalized rootHex` equals `head.blockRoot`).
- **Suggestion:** delete.
- Keep `:31` and `:158` (`Skipped slots repeat the root of the block before them`). Each explains a forward-fill in a fixture. The same fact is repeated in the `index.ts:567` helper doc, which is acceptable.

### 12. optional — add the spec link: `index.ts:608-609`

- The comment is correct and non-obvious. I checked it against the phase0 spec: the finalization rules in `weigh_justification_and_finalization` use `old_previous_justified_checkpoint.epoch + 3 == current_epoch`, and `current_epoch` is the epoch of the state being processed.
- The reviewer-calibration notes say nflaig wants a spec reference. A `consensus-specs` link to the phase0 "Justification and finalization" section would satisfy it.
- I did not confirm the exact section anchor.

## Comment inventory (all 55 added lines)

| Location | Verdict |
| --- | --- |
| `fork-choice.d.ts:149-150` | keep (public contract, matches Zig) |
| `index.ts:237` | keep, see 3 |
| `index.ts:259` | keep. Correct: `computeAnchorCheckpoint` puts a finalized anchor's checkpoint at or after `state.slot`, and `isInBlockRoots` needs `slot < state.slot` |
| `index.ts:326-329` | flag (2) |
| `index.ts:508` | delete (4) |
| `index.ts:520` | keep |
| `index.ts:530` | delete (5) |
| `index.ts:551-555` | shorten (6) |
| `index.ts:562` | keep (spec text). Optional: it omits the `slot >= 0` that the code also checks; `getAnchorDependentRoots` still has its own inline copy of the same spec comment at `:632` |
| `index.ts:567` | keep |
| `index.ts:574-577` | rewrite (7) |
| `index.ts:589` | keep |
| `index.ts:595` | rewrite (8) |
| `index.ts:603-606` | keep (the design reason for the lower bound). Optional: drop "Return the" |
| `index.ts:608-609` | keep (12) |
| `index.ts:611` | flag, contradicts code (1) |
| `store.zig:353-355` | shorten (9) |
| `checkpointSync.test.ts:346` | delete (10) |
| `checkpointSync.test.ts:356, 366, 368, 378, 388` | keep. I re-derived each slot against `getLowestAnchorAncestorSlot`: 159/95, 127, 223 and 191/127 all check out |
| `checkpointSync.test.ts:409-410` | rewrite (10) |
| `checkpointSync.test.ts:430, 451, 453-454` | keep |
| `checkpointSync.test.ts:428` | keep (wording nit) |
| `checkpointSync.test.ts:490` | keep (the anchor root would otherwise depend on the state) |
| `checkpointSync.test.ts:505` | keep (spec rule for the `Math.max(0, …)`) |
| `checkpointSync.test.ts:530` | delete (10) |
| `checkpointSync.test.ts:581` | keep (explains the skip condition) |
| `checkpointSync.test.ts:605` | keep (real-chain rule: the finalized checkpoint stays zero until a later epoch is finalized) |
| `checkpointSync.test.ts:622` | keep (gossip rule: epoch-1 attestations remain valid in epoch 2) |
| `nativeUnfinalizedAnchor.test.ts:31, 158` | keep |
| `nativeUnfinalizedAnchor.test.ts:112` | delete (11) |

## Other conventions

- Naming: `getFinalizedBlock` is semantically misleading (7). Everything else is consistent.
- Error handling: the moved `throw Error(...)` matches the surrounding native-init code. No new generic errors are introduced.
- Logging: unchanged. The one `logger?.warn` call is structured.
- Types: no `any`. The helper signatures are explicit.
- Test assertions: loops include messages.
- Minor: `initializeUnfinalized()` in `checkpointSync.test.ts` has no return type. The existing `initialize()` has none either, so I do not flag it.
