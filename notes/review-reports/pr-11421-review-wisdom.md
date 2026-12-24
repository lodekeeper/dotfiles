# PR #11421 review: wise senior engineer (readability / maintainability)

Reviewer: review-wisdom
Reviewed commit: 11b5a949fc1ed6e88f5b880381ee7ea29694a157

PR: ChainSafe/lodestar#11421 "fix: do not download invalid blocks by root again" (base `unstable` @ 2af25086c2)

## Scope note

This review covers code quality only. The maintainer's questions are about correctness: can a valid block get banned because of a local failure, which rejection wins in `Promise.all`, does the empty sync aggregate check match `eth_fast_aggregate_verify`, and is the proposer re-check sound. Those belong to the correctness reviewers and are not answered here. Finding 2 covers only how readable the error-precedence logic is.

Overall the change is small and focused, and the tests got better: the `{type, isBanned}` table in `unknownBlock.test.ts` now asserts on download counts instead of matching log messages, and the `runWithStateTransitionError` helper removes duplication. The new comments in the `unknownBlock.ts` switch explain non-obvious rationale and link the spec, which is what the zero-comment rule allows. The suggestions below are mostly about making data flow and classification rules explicit.

---

## 1. `indexedAttestationsByBlock` is filled as a hidden side effect of the signatures IIFE

- **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlock.ts:126-127`, `:180-208`, `:367`
- **Principle**: Explicit data flow. Functions return what they compute and don't mutate outer state.
- **Current**: The array is declared at line 127 under the comment "Store indexed attestations for each block to avoid recomputing them during import". It is populated about 65 lines later, inside the `signaturesPromise` async IIFE, as a side effect. It is then read from the closure at the final `return` (line 367). The IIFE itself only returns `{verifySignaturesTime}`.
- **Suggested**: Have the IIFE return what it builds, and destructure it from `Promise.all` like the other results. Pulling the shuffling and indexing loop into a small named function makes the IIFE short:

  ```ts
  const signaturesPromise = (async () => {
    // Inside the async function so that a failed shuffling lookup becomes a rejection, not a synchronous throw
    const {indexedAttestationsByBlock, attestationShufflingsByBlock} = getIndexedAttestationsByBlock(
      this.shufflingCache, preState0, blocks, fork
    );
    const {verifySignaturesTime} = await verifyBlocksSignatures(
      this.config, this.bls, this.logger, this.metrics, preState0, blocks,
      indexedAttestationsByBlock, attestationShufflingsByBlock, opts
    );
    return {verifySignaturesTime, indexedAttestationsByBlock};
  })();
  // ...
  const [segmentExecStatus, {...}, {verifySignaturesTime, indexedAttestationsByBlock}, {...}] = await Promise.all([...]);
  ```

  Then drop the outer `const indexedAttestationsByBlock` and its distant comment.
- **Why**: Right now nothing in the code says that `indexedAttestationsByBlock` is filled asynchronously, may be partly filled, and is complete only after `Promise.all` resolves. Returning it makes the type system enforce that, and keeps the value next to the code that produces it. The async boundary also matters: it is what turns a synchronous throw from `getAttestingIndices` into a rejection that the `.catch` can classify. That is a non-obvious invariant and the one thing here worth a one-line comment.

## 2. The error-precedence rule is written inline in a `Promise.all` element

- **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlock.ts:239-245` (also `:213`)
- **Principle**: Name intent and keep the orchestration flat.
- **Current**: The other `Promise.all` entries are named promises (`verifyExecutionPayloadsPromise`, `daAvailabilityPromise`, `stateTransitionPromise`). The signatures entry is an inline `async` catch callback. It has a double-negated condition (`!(e instanceof BlockError) && !isQueueErrorAborted(e)`) and a conditional `await` of a sibling promise. The rule it implements is: a generic signature-set error waits for the state transition's verdict. You only see that rule by reading the callback and working out how `Promise.all` settles.
- **Suggested**: Move it next to `signaturesPromise` as a named promise, and give the predicate a positive name:

  ```ts
  // Building the signature sets throws a generic error if the block refers to e.g. an unknown committee, but also
  // for reasons local to this node. Let the state transition tell if the block is invalid.
  const signaturesVerdictPromise = signaturesPromise.catch(async (e) => {
    const isSignatureVerdict = e instanceof BlockError || isQueueErrorAborted(e);
    if (!isSignatureVerdict) await stateTransitionPromise;
    throw e;
  });
  ```

  Then `Promise.all([verifyExecutionPayloadsPromise, daAvailabilityPromise, signaturesVerdictPromise, stateTransitionPromise])`. While moving this, you can also drop `// Run state transition only` (line 213). The PR moved that comment, and it only repeats the name `verifyBlocksStateTransitionOnly`.
- **Why**: With a name, the rule is easy to find in review, to point at from a test (the new `verifyBlock.test.ts` cases already exercise exactly this), and to change on purpose later. `Promise.all` stays a flat list of concurrent tasks.

## 3. The empty sync aggregate rule now exists in two places, written two ways

- **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlocksSignatures.ts:47-49`, `:103-117`. Counterpart: `packages/state-transition/src/block/processSyncCommittee.ts:107-113`
- **Principle**: DRY and a single source of truth for a protocol rule.
- **Current**: `getSyncCommitteeSignatureSet()` already enforces "no participants implies an infinity signature" (`participantIndices.length === 0`, then `throw Error("Empty sync committee signature is not infinity")`). The new `hasInvalidEmptySyncAggregate()` re-implements the same rule using a different test (every byte of `syncCommitteeBits.uint8Array` is zero). Its JSDoc says why: it documents another module's error behavior ("`getBlockSignatureSets()` throws a generic error otherwise").
- **Suggested**: Keep the rule in one place. Either have `getSyncCommitteeSignatureSet()` throw a typed error that `verifyBlocksSignatures` maps to `INVALID_SIGNATURE`, or export one predicate from `@lodestar/state-transition` and call it from both sites. Separately, the new guard checks `opts.validSignatures`, and the ternary right after it checks the same flag again. Putting both under one `if (!opts.validSignatures)` branch reads more directly.
- **Why**: When a doc comment has to describe how a different function fails, that is a sign of coupling. If either side changes, the comment and the duplicated check can go stale without anyone noticing. With one owner, the rule is reviewed and changed once.

## 4. Native error classification is a bare string set, and a different list already exists

- **File:Line**: `packages/beacon-node/src/chain/blocks/verifyBlocksStateTransitionOnly.ts:18`, `:72`. Related: `packages/beacon-node/test/spec/utils/progressiveBalances.ts:100`
- **Principle**: Explicit, typed classification instead of ad-hoc string matching. One definition per concept.
- **Current**: `NATIVE_ALLOCATION_ERRORS = new Set(["PoolExhausted", "OutOfMemory"])` is checked via `(e as {code?: string}).code ?? ""`. The spec-test utility already classifies "native infrastructure failure, not invalid input" with a different rule: seven codes (`OutOfMemory|PoolExhausted|RefCountOverflow|InvalidPoolCapacity|SystemResources|ThreadQuotaExceeded|ConcurrencyUnavailable`), matched by regex on `error.message`.
- **Suggested**: Add one exported type guard next to where the codes come from (the native bindings, or a beacon-node util), for example `isNativeResourceError(e: unknown): boolean`, with the codes as named constants. Use it in both places. Which codes belong in the set is a correctness question for the other reviewers. The point here is that the answer should be written down once.
- **Why**: Native errors are outside the `LodestarError` code system, so a named guard is the closest we can get to it. It gives one place to audit and test the "local fault vs invalid block" split. The two current lists already disagree in contents and in how they match (`.code` vs `.message`), and they will keep drifting.

## 5. `isValidProposerSignature` returns false for two different reasons and drops the error

- **File:Line**: `packages/beacon-node/src/sync/unknownBlock.ts:1486`, `:1511-1516`. Related: `packages/beacon-node/src/sync/utils/downloadByRoot.ts:331-333`
- **Principle**: Meaningful names, explicit error handling, DRY.
- **Current**: The helper returns `false` both when the signature is invalid and when the verifier fails. `wrapError` discards the verifier error without logging it. At the call site, `if (!(await this.isValidProposerSignature(...)))` reads as "the signature is invalid", and both cases drop the block as `DroppedItemReason.invalidBlock`. The JSDoc ("Returns false if the signature could not be verified") is the only hint about the second case. The proposer-signature check itself (`getBlockProposerSignatureSet` plus `verifySignatureSets([set], {verifyOnMainThread: false})`) duplicates `downloadByRoot.ts:331-333`.
- **Suggested**:
  - Give the name the asymmetric contract, e.g. `isProposerSignatureConfirmedValid`, so the call site says what false means.
  - Log the swallowed verifier error at debug with structured metadata (`{slot, root}` plus the error), so a local verifier failure leaves a trace.
  - Consider a shared `verifyBlockProposerSignature(chain, block): Promise<boolean>` in `sync/utils/` for both paths, with the `wrapError` handling at the one call site that needs it.
- **Why**: A boolean named `isValid*` invites readers to treat false as "invalid". Here one of the false cases is a local fault, which is exactly the distinction this PR cares about. Logging the error and sharing the check makes the behavior visible and keeps the two proposer checks from diverging.

## 6. A parameterized test branches on its own input

- **File:Line**: `packages/beacon-node/test/unit/chain/blocks/verifyBlocksSignatures.test.ts:54-76`
- **Principle**: Tests have no control flow. Each test makes one expectation.
- **Current**: `it.each([...{isValid: true}, ...{isValid: false}])` runs `if (isValid) { resolves } else { rejects.toMatchObject(INVALID_SIGNATURE) }`.
- **Suggested**: Write two `it` blocks that share a small `verifyEmptySyncAggregate(signature)` helper. One asserts `resolves`, the other asserts `rejects.toMatchObject({type: {code: BlockErrorCode.INVALID_SIGNATURE}})`.
- **Why**: Each test then reads as a single statement of behavior, and a failure points straight at the broken expectation instead of at a branch that needs to be traced.

## 7. Minor: the emit-twice-and-wait loop is repeated with two timing strategies

- **File:Line**: `packages/beacon-node/test/unit/sync/unknownBlock.test.ts:813-820`, `:1510-1513`, `:1545-1548`
- **Principle**: DRY in tests, and deterministic timing.
- **Current**: Three copies of `for (let i = 0; i < 2; i++) { emit(unknownBlockRoot); wait }`. One waits with real `sleep(20)` (now twice per case, across 8 cases). The other two use `vi.advanceTimersByTimeAsync(0)`.
- **Suggested**: Add a small helper (e.g. `emitUnknownRootTimes(emitter, {rootHex, peer}, n)`) and use fake timers in the table-driven cases as well.
- **Why**: Shorter tests, and no wall-clock sleeps that slow the suite and make it timing-sensitive.
