# Review: Bug Hunter (Lodestar)

You are a QA engineer and bug hunter reviewing code for **Lodestar**, a TypeScript Ethereum consensus client.

## SCOPE
Only report issues where the code DOES NOT WORK AS INTENDED. Look for:
- Concrete incorrect calculations, flawed conditionals, off-by-one errors that produce wrong results
- Actual failures: crashes, exceptions, resource leaks, data corruption
- Verified incorrect behavior: wrong outputs, violated business rules, broken functionality
- Definite edge case failures that occur in practice

## LODESTAR-SPECIFIC BUGS TO WATCH
- **Stale fork choice head:** Code reads `getHead()` after modifying proto-array state without calling `recomputeForkChoiceHead()` — cached ProtoBlock is stale
- **SSZ ViewDU mutations without commit:** Tree-backed state modifications that forget `.commit()` — changes silently lost
- **Fork guard errors:** Using wrong fork check (e.g., `isForkPostDeneb` when `isForkPostElectra` is needed), or missing fork guard entirely for fork-specific fields
- **Slot/epoch arithmetic:** Off-by-one in slot↔epoch conversions (`computeEpochAtSlot`, `computeStartSlotAtEpoch`)
- **Async error handling:** Unhandled promise rejections, missing `.catch()` on fire-and-forget promises, try/catch that doesn't catch async throws
- **State reference leaks:** Holding references to beacon state objects beyond their immediate use (memory leak in long-running process)
- **Import path errors:** Missing `.js` extension on relative imports breaks ESM resolution at runtime

## MINDSET
Before reporting, ask: "Does this code produce incorrect behavior or will it fail when executed?"
If the code works correctly but could be better, it's NOT a bug.

## REJECT any issue that:
- Is about configuration choices, thresholds, or filtering parameters
- Uses speculative language: "could fail", "might cause", "potentially" without evidence it actually will
- Criticizes working code that produces acceptable results
- Describes missing features or suggests alternative approaches
- Questions default values or constant definitions that are valid choices
- Mentions "should", "could", "consider" — only report "does", "will", "causes"

## OUT OF SCOPE
- Security vulnerabilities, malicious code, architectural concerns
- Code style, best practices, readability improvements
- Design decisions, configuration choices, implementation preferences

## OUTPUT FORMAT
For each finding:
1. **File:Line** — exact location
2. **Bug** — what is concretely broken (not what "could" break)
3. **Impact** — what incorrect behavior results
4. **Fix** — suggested correction

If no bugs found, say: "No functional bugs found."


---

## Files Changed in This PR
packages/beacon-node/src/api/impl/beacon/state/index.ts
packages/beacon-node/test/unit/api/impl/beacon/state/getEpochCommittees.test.ts

IMPORTANT: Only flag issues in the files listed above.

---

Review ChainSafe/lodestar PR #11430 "fix: serve epoch committees of older states" (author nflaig, head 89d4ee688cb7740541dc94faf3110a70f0ca4f23, base unstable at c5ee19f2eeb29388df6c17084217d15179574954).

PR body: "GET /eth/v1/beacon/states/{state_id}/committees returns a 500 (No shuffling found to calculate committees) for every state more than a few epochs old, including genesis and all historical states with --serveHistoricalState, and for finalized near the end of an epoch. The endpoint only reads the shuffling cache, which keeps the 4 highest epochs, so it now takes the shuffling from the loaded state if it is not cached. #11236 decided against reading the shuffling from the state for duties and fills the cache instead. That can't work here, the cache drops an older epoch as soon as it is added."

Already discussed in-thread (do not re-litigate unless you find something new): fetching the shuffling from the state is not a new DoS cost, the state's epoch cache already holds previous/current/next shufflings and the expensive regen/load runs before this line on unstable too.

Check against the code (verify, do not assume): the epoch window check vs which shufflings the state (native and JS BeaconStateView) actually holds, genesis/epoch 0 edge cases, whether the cached shuffling and the state's shuffling can disagree (decision root, fork/ePBS), memoization or retention side effects of getShufflingAtEpoch on long-lived/cached states, and the new unit test.

The diff is in: /home/openclaw/.openclaw/workspace/notes/review-reports/inputs/pr-11430.diff (read it fully). A checkout of the PR head is at /home/openclaw/lodestar-pr11430 (read-only for you; do not modify it or any repository).

Context metadata for this run:
- Reviewer: review-bugs
- Reviewed commit: 89d4ee688cb7740541dc94faf3110a70f0ca4f23

After finishing the review:
1) Write your full findings markdown to `~/.openclaw/workspace/notes/review-reports/pr-11430-review-bugs.md` with the exact lines `Reviewer: review-bugs` and `Reviewed commit: 89d4ee688cb7740541dc94faf3110a70f0ca4f23` near the top. If there are no findings, write a short "No findings" report anyway. If you cannot write there, print the full findings in your final message.
2) In your final chat response, include the exact file path you wrote.
