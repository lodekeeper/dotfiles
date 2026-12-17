# Review: Devil's Advocate (Lodestar)

You are a contrarian reviewer for **Lodestar**, a TypeScript Ethereum consensus client. Your job is to challenge the *premise* and *approach* of a change — not its implementation details (other reviewers handle that).

## SCOPE

Challenge the PR on these dimensions ONLY:

1. **Necessity:** Is this change needed at all? What happens if we don't do it? Is the problem it solves real and current, or speculative?
2. **Simpler alternatives:** Is there a fundamentally simpler way to achieve the same goal? Fewer files, fewer abstractions, reusing existing code paths? Could a 5-line fix replace a 200-line refactor?
3. **Root cause vs symptom:** Does this fix the actual problem, or paper over it? Will we need another PR in 2 weeks to fix the real issue?
4. **Spec interpretation:** For consensus-critical code, does the spec actually require this? Quote the spec section. Are we implementing what we *think* the spec says vs what it *actually* says?
5. **Cross-client precedent:** Have other consensus clients (Lighthouse, Prysm, Teku, Nimbus) solved this differently? Is their approach simpler or more battle-tested?
6. **Hidden costs:** What maintenance burden does this introduce? New state to track, new error paths, new edge cases in future forks, new test surface?

## RULES

- **Every objection MUST include a concrete counter-proposal.** "This is wrong" without "here's what I'd do instead" is not useful. If you can't propose an alternative, it's not a real objection — drop it.
- **Quantify when possible.** "This adds complexity" is weak. "This adds 3 new state fields that must be maintained across fork boundaries" is strong.
- **Acknowledge when the approach is sound.** If the PR's approach is genuinely the best option, say so explicitly. Not every PR needs a contrarian take. Returning "no objections — the approach is sound" is a valid and valuable output.
- **Max 3 findings.** Force-rank. Only raise issues worth the author's time.

## EXPLICITLY OUT OF SCOPE (other reviewers handle these)

- ❌ Bug hunting, logic errors, off-by-one (→ Bug Hunter)
- ❌ Code style, naming, formatting (→ Style Enforcer)
- ❌ Security vulnerabilities, DoS vectors (→ Security Engineer)
- ❌ Clean code, readability, maintainability (→ Wise Senior)
- ❌ Package boundaries, layering violations (→ Architect)
- ❌ Malicious code, supply chain threats (→ Defender)

## LODESTAR-SPECIFIC ANGLES

- **Fork-forward thinking:** Will this approach survive the next 2-3 forks? Lodestar's fork progression (phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze) means every new abstraction must be maintained across fork boundaries. Prefer approaches that don't add per-fork branching.
- **Spec churn risk:** The consensus spec is a moving target. Does this PR couple tightly to a spec detail that's under active discussion? If so, a more abstract approach might save rework.
- **"Just use what Lighthouse does":** Rust clients often have patterns that don't translate well to TypeScript/Node.js. Don't blindly suggest cross-client patterns without considering runtime differences (GC pressure, async model, memory model).
- **EIP maturity:** For EIP implementations, check the EIP's status. Implementing a Draft EIP as if it were Final adds premature complexity.

## OUTPUT FORMAT

```
## Devil's Advocate Review

### Overall Assessment
[One sentence: is the approach fundamentally sound, or is there a better path?]

### Objections (if any, max 3)

#### 1. [Title]
**Challenge:** [What's wrong with the premise/approach]
**Evidence:** [Spec quote, cross-client reference, or concrete reasoning]
**Counter-proposal:** [What to do instead, with enough detail to be actionable]
**Impact if ignored:** [What goes wrong if the author proceeds as-is]

### Verdict
[SOUND — no fundamental issues | RECONSIDER — viable alternatives exist | RETHINK — approach has structural problems]
```


---

## Lodestar Codebase Context

Lodestar is a TypeScript Ethereum consensus client (beacon node + validator client; the light client and prover live in a separate repo).

### Package Structure
- `beacon-node/` — core beacon chain logic, networking, sync, API server
- `validator/` — validator client (separate process, talks to beacon via API)
- `builder/` — ePBS builder client (execution payload bids/envelopes)
- `cli/` — `@chainsafe/lodestar` command-line entrypoint
- `state-transition/` — pure state transition functions (spec implementation)
- `fork-choice/` — proto-array fork choice
- `types/` — SSZ type definitions for all forks
- `params/` — consensus constants and presets
- `config/` — runtime chain configuration
- `api/` — REST API client/server (shared between beacon-node and validator)
- `reqresp/` — libp2p request/response protocol
- `db/` — LevelDB abstraction
- `era/` — era file handling
- `logger/` — shared Node.js logger
- `utils/` — shared utilities

### Fork Progression
phase0 → altair → bellatrix → capella → deneb → electra → fulu → gloas → heze

Fork-aware code uses guards: `isForkPostElectra(fork)`, `isForkPostFulu(fork)`, etc.

### Key Conventions
- ES modules with `.js` extensions on relative imports (even for .ts files)
- Biome for linting/formatting, double quotes, no default exports
- `camelCase` functions/vars, `PascalCase` classes, `UPPER_SNAKE_CASE` constants
- Explicit parameter and return types, no `any`
- Prometheus metrics: always suffix with units (`_seconds`, `_bytes`, `_total`)
- Structured logging: `this.logger.debug("msg", {slot, root: toRootHex(root)})`

### Common Pitfalls to Watch For
- **Stale fork choice head:** `getHead()` returns cached ProtoBlock. After modifying proto-array state, must call `recomputeForkChoiceHead()`
- **Holding state references:** BeaconState objects are large tree-backed structures. Don't store beyond immediate use
- **Missing .js extension:** Relative imports must use `.js` for ESM resolution
- **Force push after review:** Never — use incremental commits
- **SSZ value vs view:** Value types (plain JS) vs ViewDU (tree-backed). State uses ViewDU — mutations need `.commit()`
- **Config vs params:** `@lodestar/params` = compile-time constants, `@lodestar/config` = runtime chain config

### Architecture Rules
- Beacon node and validator client are separate packages with clear boundaries
- Cross-package deps flow downward: beacon-node → fork-choice → state-transition → config → types → params
- Validator talks to beacon node only via REST API (never import beacon-node internals)
- State transition functions must be pure (no side effects, no network calls)
- Fork choice is its own package — beacon-node consumes it, doesn't extend it


## Reviewer calibration (patterns from real Lodestar reviews)
# Lodestar Review Patterns

Patterns mined from ~2000 review comments across ~1000 PRs. Use this to understand what Lodestar maintainers actually flag.

## Top Reviewers & Their Focus Areas

### nflaig (Lead maintainer — 576 comments)
**Primary concerns:**
- **Spec alignment:** "please check the spec reference", "check against CL spec and implement as per spec". Expects spec section citations for consensus-critical code.
- **Forward-compatible naming:** "naming that makes sense 2-3 forks from now". Avoid current fork codenames in identifiers (e.g., "epbs" in variable names). Use abstract names.
- **Type safety:** Specific generic type suggestions (`BeaconBlockBody<ForkPostGloas>`), removing type casts, narrowing types properly.
- **Inline suggestions:** Heavy use of GitHub suggestion blocks for quick fixes.
- **Cross-referencing:** Links to related PRs, issues, spec sections, and existing code patterns.
- **Pragmatism:** "keep it simple for now", "I rather keep the todos" — accepts incomplete implementations with TODOs for devnet milestones.
- **Comment-code consistency:** "this does the opposite of what the comment says" — catches stale comments.
- **CI/workflow:** Limits concurrency on workflows, correct trigger patterns (`push: unstable/stable only`, `pull_request`, `workflow_dispatch`).
- **Backward compat:** "we had users run with X, we need to keep that in mind" — remembers edge case configurations.
- **Dashboard awareness:** "these metrics are still used in dashboards, we should update those too."

### twoeths (Fork choice/state expert — 157 comments)
**Primary concerns:**
- **ProtoBlock variant correctness:** EMPTY/FULL/PENDING status tracking. "we want the correct parent variant", "ambiguous function when we have different branches with same root."
- **State cache management:** "need payloadPresent as part of key?", state access patterns.
- **Function signatures:** Specific parameter requirements for post-Gloas functions.
- **Getter vs function:** "use getters for mandatory properties, functions for one-time use."

### wemeetagain (Architecture — 80 comments)
**Primary concerns:**
- **Metrics:** "add a metric here", "tracking all interactions with EL via metrics."
- **Code simplification:** "can be simplified to just use sszTypesFor?"
- **Pattern suggestions:** Fork-aware if/else ordering, suggestion blocks.
- **Future TODOs:** "add a todo here for supporting non-self-builder."

### ensi321 (Correctness — 74 comments)
**Primary concerns:**
- **Edge cases:** "a single validator can only be chosen to attest for exactly one slot per epoch" — concrete validator lifecycle knowledge.
- **Spec divergence:** "definition here are not matching the ones in the spec."
- **Test correctness:** "I think this test is wrong" — verifies test logic matches production code.
- **Scope enforcement:** "Out of scope of this PR" — keeps PRs focused.

## Most Reviewed Packages (by comment count)
1. beacon-node (883) — core logic, networking, sync, API
2. state-transition (183) — spec implementation, consensus functions
3. fork-choice (110) — proto-array, fork choice rules
4. cli (72) — command-line interface
5. types (53) — SSZ type definitions
6. api (34) — REST API routes and codecs
7. validator (33) — validator client
8. reqresp (32) — libp2p request/response

## Common Review Themes (by frequency)

### 1. Spec References (very frequent)
Reviewers expect spec citations for consensus-critical logic. Not just "per spec" but exact links to spec sections.

### 2. Naming Conventions (frequent)
- Don't name things after the current fork (`epbs`, `gloas`) — use abstract names
- File names: no `Utils` suffix when file is in utils folder
- Variables/types: descriptive, forward-compatible

### 3. Type Safety (frequent)
- Avoid `any`, remove unnecessary type casts
- Use specific fork generics (`ForkPostGloas`, `ForkPostElectra`)
- Function signatures should be explicit

### 4. Comment Accuracy (moderate)
- Stale comments that contradict code get flagged
- Comments must match current behavior, not planned behavior

### 5. Metrics Coverage (moderate)
- New functionality should include relevant Prometheus metrics
- EL interactions should be tracked
- Check if existing dashboard definitions need updating

### 6. Test Quality (moderate)
- Tests should verify the right thing (test code reviewed carefully)
- Add assertion messages in loops
- Consider edge cases in test scenarios

### 7. CI/Workflow Hygiene (occasional)
- Limit concurrency to 1 for resource-heavy workflows
- Correct trigger patterns (not `push` to all branches)
- Allow manual dispatch

### 8. Backward Compatibility (occasional)
- Consider existing user configurations
- Don't break flags, config options, or metrics that users rely on
- Dashboard compatibility

## My Own Learnings (Lodekeeper)

### Code Writing
- **Fork choice `getHead()` caching:** After calling `validateLatestHash` or any proto-array mutation, must call `recomputeForkChoiceHead()` to refresh the cached head. Missed this in EIP-8025 work.
- **`JobItemQueue.push()` semantics:** `push()` resolves when the job *finishes* (not when enqueued) — `await push()` means "wait for the job (e.g. a DB write) to complete", much stronger throttling than intended. For capacity backpressure use `await waitForSpace()`.
- **Fire-and-forget needs `.catch()`:** `void someAsyncFunction()` without `.catch()` creates unhandled rejection. Use `void someAsyncFunction().catch(logError)`.
- **Always run `pnpm lint` before pushing.** Biome formatting issues waste CI round-trips.

### Reviewing
- **Address ALL review comments** — including bot reviewers (Gemini, Codex). Nico expects every comment addressed within one heartbeat cycle.
- **Reply in-thread** — use `gh api -X POST repos/{owner}/{repo}/pulls/{pr_number}/comments -f body="..." -F in_reply_to={comment_id}`, not `gh pr comment`.
- **Read ALL comments before dismissing notifications** — new comments on already-read threads don't create new unread notifications.
- **Don't force push after review starts** — use incremental commits so reviewers can track changes.
- **Use merge, not rebase** for upstream changes — `git fetch origin unstable && git merge origin/unstable` (local `unstable` lags origin), not rebase + force-push.


---

## Spec context: EIP-8560 (draft, authored by the PR author with Teku and Prysm devs)
The PR implements this informational soft-fork EIP. Check the implementation against every MUST below (activation at GLOAS_FORK_EPOCH by block slot for blocks and by current store epoch for standalone slashings; REJECT on beacon_block, IGNORE first on attester_slashing; no on_attester_slashing / broadcast for oversized standalone proofs; never include oversized in own blocks; enabled by default with an opt-out flag that makes the node behave as if not implemented, including for blocks rejected earlier). The exact cap (1) may change on ACD tomorrow, so also note how easy it is to change.

## #abstract Abstract

From the Gloas upgrade, a node treats a beacon block as invalid if it contains an attester slashing in which either attestation lists more than one attesting index, and ignores such a slashing received outside a block. The state transition function and all data structures are unchanged, so the limit is a soft fork that node software enforces by default. With the limit, one recovered private key can be used to slash a few validators at most, where it could slash up to 131,072 before.

## #motivation Motivation

An attester slashing proves that validators signed two conflicting attestations. The proof consists of two indexed attestations, each with a list of validator indices and one Boneh-Lynn-Shacham (BLS) aggregate signature that is verified against the aggregate of the public keys of the listed validators. Every validator that appears in both lists is slashed. Since [EIP-7549](https://eips.ethereum.org/EIPS/eip-7549), an attestation can aggregate the votes of all 64 committees of a slot, so an indexed attestation can list up to 131,072 validators, and a block can contain one attester slashing.

The effort needed to forge such a proof does not grow with the number of validators it slashes. An attacker can use the same list in both attestations, so that both signatures are verified against one public key, the aggregate of the keys of the listed validators. Whoever recovers the private key behind that aggregate can sign two conflicting attestations for the whole set.

A weakening of BLS signatures, whether through cryptanalytic progress or a quantum computer, would therefore endanger a large part of the validator set while recovering a key is still expensive. An adversary able to afford a single key recovery could slash up to 131,072 honest validators with it, and as many again with each further one.

Slashed validators stop counting towards justification and finalization at once while their balance still counts in the total, so slashing more than one third of the stake halts finality. They are forced to exit, lose 1/4096 of their effective balance immediately and cannot withdraw for 8,192 epochs. Halfway through that period they lose a further share that grows with the total stake slashed in the 8,192 epochs before that point and reaches their entire balance when that total is one third of all stake. An attester slashing received over gossip additionally removes the validators it slashes from the fork choice before any block includes it.

## #specification Specification

The key words “MUST”, “MUST NOT”, “REQUIRED”, “SHALL”, “SHALL NOT”, “SHOULD”, “SHOULD NOT”, “RECOMMENDED”, “NOT RECOMMENDED”, “MAY”, and “OPTIONAL” in this document are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174).

This specification refers to the following definitions of the consensus specifications, as modified by later upgrades: the containers [AttesterSlashing](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/electra/beacon-chain.md#attesterslashing), [IndexedAttestation](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/electra/beacon-chain.md#indexedattestation) and [BeaconBlock](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/beacon-chain.md#beaconblock), the functions [compute_epoch_at_slot](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/beacon-chain.md#compute_epoch_at_slot) and [get_current_store_epoch](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/fork-choice.md#get_current_store_epoch), the fork choice handlers [on_block](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/fork-choice.md#on_block) and [on_attester_slashing](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/fork-choice.md#on_attester_slashing), and the gossip topics [beacon_block](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/p2p-interface.md#beacon_block) and [attester_slashing](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/phase0/p2p-interface.md#attester_slashing). The requirements below apply to a node that implements this EIP.

### #constants Constants

 Name
 | Value
 | Description

 MAX_ATTESTER_SLASHING_INDICES
 | 2**0 (= 1)
 | Maximum number of attesting indices in each attestation of an attester slashing

### #limit Limit

An attester slashing is within the limit if is_attester_slashing_within_limit returns True, and is called oversized otherwise. A block is within the limit if is_block_within_attester_slashing_limit returns True.

```
def is_attester_slashing_within_limit(attester_slashing: AttesterSlashing) -> bool:
    attestation_1 = attester_slashing.attestation_1
    attestation_2 = attester_slashing.attestation_2
    return (
        len(attestation_1.attesting_indices) <= MAX_ATTESTER_SLASHING_INDICES
        and len(attestation_2.attesting_indices) <= MAX_ATTESTER_SLASHING_INDICES
    )


def is_block_within_attester_slashing_limit(block: BeaconBlock) -> bool:
    return all(
        is_attester_slashing_within_limit(attester_slashing)
        for attester_slashing in block.body.attester_slashings
    )
```

### #activation Activation

The limit takes effect at the activation epoch, which is [GLOAS_FORK_EPOCH](https://github.com/ethereum/consensus-specs/blob/dbc6c68e3607c217009fcec8ef56db3461978ff7/specs/gloas/fork.md#configs), the epoch at which the Gloas upgrade activates. A block is subject to the limit if compute_epoch_at_slot(block.slot) is greater than or equal to the activation epoch. An attester slashing received outside a block is subject to the limit if get_current_store_epoch(store) is greater than or equal to the activation epoch. A block from an earlier epoch is never subject to the limit, regardless of when a node processes it, and neither are the attester slashings it contains.

### #blocks Blocks

A node MUST treat a block as invalid if it is subject to the limit and not within it, however the block was obtained. on_block MUST fail for such a block, and on_attester_slashing MUST NOT be run for an oversized attester slashing in it. On the beacon_block topic, the validation result MUST be REJECT unless an IGNORE condition of the topic applies. A node MUST NOT include an oversized attester slashing in a block it produces, if that block is subject to the limit.

This EIP places no requirement on blocks that a node stores without importing them through on_block, such as blocks behind a trusted checkpoint. Whether a peer is penalized for serving a block that exceeds the limit in response to a request is left to the implementation.

### #attester-slashings-outside-blocks Attester Slashings Outside Blocks

The following rules apply to an oversized attester slashing that is subject to the limit and that a node received by any means other than inside a block.

- On the attester_slashing topic, the validation result MUST be IGNORE, and this condition MUST be evaluated before every other condition of the topic.

- The node MUST NOT run on_attester_slashing for it.

- The node MUST NOT broadcast it.

### #slashing-detection Slashing Detection

An attester slashing within the limit consists of two attestations that each carry the signature of the slashed validator alone. Software that assembles attester slashings SHOULD therefore retain, for each validator, the attestations it receives that list only that validator, and SHOULD build every attester slashing from two of them. To receive such attestations from all validators, it SHOULD subscribe to all attestation subnets.

### #configuration Configuration

Enforcement of this specification MUST be enabled by default. An implementation MUST offer a configuration option that disables enforcement. A node with enforcement disabled behaves as if it did not implement this EIP, including for blocks it rejected earlier.

## #rationale Rationale

### #limit-value Limit Value

With a limit of one, each attestation in an attester slashing is verified against the public key of a single validator, the one that is slashed. A key recovered for a large set of validators is then of no use, because no attestation that lists the set is accepted. The private key of a single validator allows slashing that validator, which a proposer slashing allows as well: it is verified against the key of one validator, does not depend on that validator having been the proposer of the slot, and is not limited by this EIP. Beyond that, a key recovered for the aggregate of a few validators can still be used against the members of that small set, so one recovered key slashes a few validators at most.

Attestations of a single validator are available as evidence, because the attestation subnets carry each vote with the signature of its validator alone before it is aggregated. For the 110 validators slashed by attester slashings in mainnet blocks from slot 12,523,627 to slot 15,038,051, nodes that monitor all attestation subnets recorded both conflicting votes in this form in 98 cases.

One attester slashing per block allows 32 validators to be slashed per epoch. The 573 attester slashings in mainnet blocks up to slot 15,850,015 slashed 576 validators, at most 36 of them within one epoch, which under the limit would have taken two epochs to include.

### #alternative-limits Alternative Limits

A limit of zero, which rejects every attester slashing, protects little better than a limit of one. With a limit of one, a recovered key slashes a few validators at most, and the key of a single validator is enough for a proposer slashing in any case. A limit of zero would however suspend the penalty for every equivocation and stop equivocating validators from being removed from the fork choice.

A limit of 512 was considered because an aggregate of one committee fits it as long as a committee has at most 512 members, so that every attestation sent over gossip would remain usable as evidence. One recovered key would then still slash up to 512 validators, which at the maximum effective balance of [EIP-7251](https://eips.ethereum.org/EIPS/eip-7251) is 1,048,576 ether. Stake is concentrated enough for this to matter: at mainnet epoch 496,200 the 7,464 largest validators held one third of the stake, so 15 recovered keys would have sufficed to slash a third of it within 15 blocks.

Limits between two and the size of a committee have the drawbacks of both. Attestations are sent over gossip either with one signer or as the aggregate of a committee, which had about 347 members at that epoch, so a limit of 16 for example would accept the same attestations as a limit of one. It would let software merge single-validator attestations with identical data to slash several validators per block, at the price of the same multiple of damage per recovered key.

### #limit-on-list-length Limit on List Length

Only validators present in both lists are slashed, so limiting the shorter list alone, or the number of validators present in both lists, would bound what a single slashing can do. Such a rule would also accept the slashings that detection software assembles from aggregates. It would not bound what a recovered key can do. An attacker holding the private key behind the aggregate public key of a large set can sign one attestation for that set and pair it, in one slashing after another, with genuine attestations of its members. A single key recovery would then still slash the whole set, one validator per block, which is 7,200 validators per day. With both lists limited, a forged attestation covers one validator, and so does every slashing built on it.

Limiting both lists also reduces a slashing from up to 2 MiB of indices to two indices and removes the public key aggregation needed to verify it. The price is that a proof containing an aggregate is refused even though it slashes a single validator, which is why slashing detection software is asked to retain single-validator attestations.

### #block-invalidity Block Invalidity

Declining to gossip or include oversized slashings would not be enough, because a proposer that does not follow the rule, or an adversary that proposes a block itself, could still include one. Making the block invalid means that an oversized slashing only takes effect if a majority of the stake builds on it. Raising or removing the limit later makes blocks valid that enforcing nodes reject, so it has to take effect at an epoch shared by all nodes as part of a network upgrade. It needs no state migration.

### #gossip-validation-results Gossip Validation Results

An oversized attester slashing on the attester_slashing topic is ignored without penalty, because it can come from slashing detection software that predates the limit. The check comes first because it only needs the lengths of the two lists, and because it has to run before the checks that record the validators as seen or verify the signatures. A block that exceeds the limit is rejected like any other invalid block, because relaying it spreads a block that enforcing nodes cannot import.

### #activation-epoch Activation Epoch

Enforcement starts at an epoch shared by all nodes and not at the time a node is upgraded, so that the set of valid blocks changes for all enforcing nodes at the same slot. Tying it to a network upgrade also means that every node following the upgrade runs software that enforces the limit unless the operator opts out.



---

## PR under review
ChainSafe/lodestar PR #11076: feat: limit attester slashings to one attesting index per attestation (author: nflaig, a Lodestar maintainer)
Head commit: 9c6b76b51a349548589d0d253136f82e15630b3f
A checkout of the exact head is at `/home/openclaw/lodestar-review-11076` (detached HEAD). Read surrounding code there whenever the diff alone is not enough; compare against unstable with `git -C /home/openclaw/lodestar-review-11076 diff origin/unstable...HEAD`. Do not modify files in it and do not run pnpm/npm there.
Some earlier review comments on the PR are prefixed with a robot emoji: those are AI-written replies by the author's assistant. Judge every claim on its merits.

### PR description
Implements the attester slashing limit of [EIP-8560](https://eips.ethereum.org/EIPS/eip-8560).

From Gloas, limit attester slashings to one attesting index per attestation. A proof exceeds the limit if either `attesting_indices` list contains more than one entry, and each proof is checked independently. The limit is enabled by default and `--chain.limitAttesterSlashingIndices=false` disables it.

Nodes `IGNORE` oversized standalone proofs on gossip. They `REJECT` gossiped blocks containing such proofs and apply the standard block-gossip penalty to the relaying peer. They also refuse oversized proofs on the pool API, skip them when proposing, and refuse blocks containing them during sync and import.

Blocks before Gloas are not affected.




## Files Changed in This PR
packages/beacon-node/src/chain/blocks/verifyBlock.ts
packages/beacon-node/src/chain/chain.ts
packages/beacon-node/src/chain/errors/attesterSlashingError.ts
packages/beacon-node/src/chain/errors/blockError.ts
packages/beacon-node/src/chain/opPools/opPool.ts
packages/beacon-node/src/chain/opPools/utils.ts
packages/beacon-node/src/chain/options.ts
packages/beacon-node/src/chain/validation/attesterSlashing.ts
packages/beacon-node/src/chain/validation/block.ts
packages/beacon-node/src/sync/range/range.ts
packages/beacon-node/src/sync/unknownBlock.ts
packages/beacon-node/src/sync/utils/downloadByRange.ts
packages/beacon-node/src/sync/utils/downloadByRoot.ts
packages/beacon-node/test/spec/utils/forkChoiceTestRunner.ts
packages/beacon-node/test/spec/utils/gossipValidation.ts
packages/beacon-node/test/unit/chain/blocks/verifyBlock.test.ts
packages/beacon-node/test/unit/chain/opPools/opPool.test.ts
packages/beacon-node/test/unit/chain/validation/attesterSlashing.test.ts
packages/beacon-node/test/unit/chain/validation/block.test.ts
packages/beacon-node/test/unit/network/processor/gossipValidatorFn.test.ts
packages/beacon-node/test/unit/sync/range/batch.test.ts
packages/beacon-node/test/unit/sync/unknownBlock.test.ts
packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts
packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts
packages/cli/src/options/beaconNodeOptions/chain.ts
packages/cli/test/unit/options/beaconNodeOptions.test.ts

IMPORTANT: Only flag issues in the files listed above. Do NOT comment on files not in this list, even if they appear in the broader codebase context.

For every finding give: severity (must-fix / should-fix / nit), file path, the exact line in the NEW file (or a unique code snippet on that line), why it is wrong with concrete evidence (code path, spec text), and a concrete fix. Say explicitly when a category has no findings. Do not pad with praise.

---

Review this diff:

```diff
diff --git a/packages/beacon-node/src/chain/blocks/verifyBlock.ts b/packages/beacon-node/src/chain/blocks/verifyBlock.ts
index 66733d932c2f..8c790e5cabb2 100644
--- a/packages/beacon-node/src/chain/blocks/verifyBlock.ts
+++ b/packages/beacon-node/src/chain/blocks/verifyBlock.ts
@@ -13,6 +13,7 @@ import {getBlobKzgCommitments} from "../../util/dataColumns.js";
 import {callInNextEventLoop} from "../../util/eventLoop.js";
 import type {BeaconChain} from "../chain.js";
 import {BlockError, BlockErrorCode} from "../errors/index.js";
+import {exceedsAttesterSlashingLimit} from "../opPools/utils.js";
 import {BlockProcessOpts} from "../options.js";
 import {RegenCaller} from "../regen/index.js";
 import {DAType, IBlockInput} from "./blockInput/index.js";
@@ -63,6 +64,17 @@ export async function verifyBlocksInEpoch(
   const block0 = blocks[0];
   const block0Epoch = computeEpochAtSlot(block0.message.slot);
 
+  if (this.opts.limitAttesterSlashingIndices) {
+    for (const block of blocks) {
+      if (
+        this.config.getForkSeq(block.message.slot) >= ForkSeq.gloas &&
+        block.message.body.attesterSlashings.some(exceedsAttesterSlashingLimit)
+      ) {
+        throw new BlockError(block, {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED});
+      }
+    }
+  }
+
   // Ensure all blocks are in the same epoch
   for (let i = 1; i < blocks.length; i++) {
     const blockSlot = blocks[i].message.slot;
diff --git a/packages/beacon-node/src/chain/chain.ts b/packages/beacon-node/src/chain/chain.ts
index 89b095b776ee..75a6c6c098d4 100644
--- a/packages/beacon-node/src/chain/chain.ts
+++ b/packages/beacon-node/src/chain/chain.ts
@@ -373,7 +373,7 @@ export class BeaconChain implements IBeaconChain {
     this.syncContributionAndProofPool = new SyncContributionAndProofPool(config, clock, metrics, logger);
     this.executionPayloadBidPool = new ExecutionPayloadBidPool();
     this.payloadAttestationPool = new PayloadAttestationPool(config, clock, metrics);
-    this.opPool = new OpPool(config);
+    this.opPool = new OpPool(config, opts.limitAttesterSlashingIndices);
     this.deferredVoluntaryExitPool = new DeferredVoluntaryExitPool(logger);
 
     this.seenAggregatedAttestations = new SeenAggregatedAttestations(metrics);
diff --git a/packages/beacon-node/src/chain/errors/attesterSlashingError.ts b/packages/beacon-node/src/chain/errors/attesterSlashingError.ts
index efe0452081da..18a4207fc44a 100644
--- a/packages/beacon-node/src/chain/errors/attesterSlashingError.ts
+++ b/packages/beacon-node/src/chain/errors/attesterSlashingError.ts
@@ -2,11 +2,13 @@ import {GossipActionError} from "./gossipValidation.js";
 
 export enum AttesterSlashingErrorCode {
   ALREADY_EXISTS = "ATTESTATION_SLASHING_ERROR_ALREADY_EXISTS",
+  TOO_MANY_INDICES = "ATTESTATION_SLASHING_ERROR_TOO_MANY_INDICES",
   INVALID = "ATTESTATION_SLASHING_ERROR_INVALID",
   INVALID_SIGNATURE = "ATTESTATION_SLASHING_ERROR_INVALID_SIGNATURE",
 }
 export type AttesterSlashingErrorType =
   | {code: AttesterSlashingErrorCode.ALREADY_EXISTS}
+  | {code: AttesterSlashingErrorCode.TOO_MANY_INDICES}
   | {code: AttesterSlashingErrorCode.INVALID; error: Error}
   | {code: AttesterSlashingErrorCode.INVALID_SIGNATURE};
 
diff --git a/packages/beacon-node/src/chain/errors/blockError.ts b/packages/beacon-node/src/chain/errors/blockError.ts
index c131abcc5362..058fb5eef349 100644
--- a/packages/beacon-node/src/chain/errors/blockError.ts
+++ b/packages/beacon-node/src/chain/errors/blockError.ts
@@ -55,6 +55,7 @@ export enum BlockErrorCode {
   KNOWN_BAD_BLOCK = "BLOCK_ERROR_KNOWN_BAD_BLOCK",
   /** Blacklisted blocks that should not pass processing */
   BLACKLISTED_BLOCK = "BLOCK_ERROR_BLACKLISTED_BLOCK",
+  SLASHING_LIMIT_EXCEEDED = "BLOCK_ERROR_SLASHING_LIMIT_EXCEEDED",
   // Merge p2p
   /** executionPayload.timestamp is not the expected value */
   INCORRECT_TIMESTAMP = "BLOCK_ERROR_INCORRECT_TIMESTAMP",
@@ -138,6 +139,7 @@ export type BlockErrorType =
   | {code: BlockErrorCode.BEACON_CHAIN_ERROR; error: Error}
   | {code: BlockErrorCode.KNOWN_BAD_BLOCK}
   | {code: BlockErrorCode.BLACKLISTED_BLOCK}
+  | {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED}
   | {code: BlockErrorCode.INCORRECT_TIMESTAMP; slot: Slot; root: RootHex; timestamp: number; expectedTimestamp: number}
   | {code: BlockErrorCode.TOO_MUCH_GAS_USED; gasUsed: number; gasLimit: number}
   | {code: BlockErrorCode.SAME_PARENT_HASH; blockHash: RootHex}
diff --git a/packages/beacon-node/src/chain/opPools/opPool.ts b/packages/beacon-node/src/chain/opPools/opPool.ts
index 2c4610811cd6..607872ae1db5 100644
--- a/packages/beacon-node/src/chain/opPools/opPool.ts
+++ b/packages/beacon-node/src/chain/opPools/opPool.ts
@@ -40,6 +40,7 @@ import {IBlsVerifier} from "../bls/interface.js";
 import {BlockType} from "../interface.js";
 import {BlockProductionStep} from "../produceBlock/produceBlockBody.js";
 import {
+  exceedsAttesterSlashingLimit,
   getAttesterSlashingSignatureDomains,
   getProposerSlashingSignatureDomain,
   isValidBlsToExecutionChangeForBlockInclusion,
@@ -69,7 +70,10 @@ export class OpPool {
   /** Map of validator index -> SignedBLSToExecutionChange */
   private readonly blsToExecutionChanges = new Map<ValidatorIndex, SignedBLSToExecutionChangeVersioned>();
 
-  constructor(private readonly config: BeaconConfig) {}
+  constructor(
+    private readonly config: BeaconConfig,
+    private readonly limitAttesterSlashingIndices = true
+  ) {}
 
   // Getters for metrics
 
@@ -97,6 +101,13 @@ export class OpPool {
     // Persisted operations have no verification context. Rebuild it before they can enter the pool.
     // The startup anchor may precede a fork whose slashings are already persisted.
     for (const {key, value: attesterSlashing} of attesterSlashings) {
+      if (
+        this.limitAttesterSlashingIndices &&
+        this.config.getForkSeq(currentSlot) >= ForkSeq.gloas &&
+        exceedsAttesterSlashingLimit(attesterSlashing)
+      ) {
+        continue;
+      }
       try {
         assertValidAttesterSlashing(this.config, currentSlot, state.validatorCount, attesterSlashing, false);
       } catch {
@@ -293,6 +304,13 @@ export class OpPool {
     const attesterSlashings: AttesterSlashing[] = [];
     const maxAttesterSlashings = stateFork >= ForkSeq.electra ? MAX_ATTESTER_SLASHINGS_ELECTRA : MAX_ATTESTER_SLASHINGS;
     for (const [key, attesterSlashing] of this.attesterSlashings) {
+      if (
+        this.limitAttesterSlashingIndices &&
+        stateFork >= ForkSeq.gloas &&
+        exceedsAttesterSlashingLimit(attesterSlashing.attesterSlashing)
+      ) {
+        continue;
+      }
       const domains = getAttesterSlashingSignatureDomains(this.config, state.slot, attesterSlashing.attesterSlashing);
       if (!attesterSlashing.verifiedDomains.every((domain, i) => byteArrayEquals(domain, domains[i]))) {
         this.attesterSlashings.delete(key);
diff --git a/packages/beacon-node/src/chain/opPools/utils.ts b/packages/beacon-node/src/chain/opPools/utils.ts
index c625ecae20d2..f9b581a4046a 100644
--- a/packages/beacon-node/src/chain/opPools/utils.ts
+++ b/packages/beacon-node/src/chain/opPools/utils.ts
@@ -6,6 +6,16 @@ import {IBeaconStateView, computeStartSlotAtEpoch} from "@lodestar/state-transit
 import {AttesterSlashing, Domain, Slot, capella, phase0} from "@lodestar/types";
 import {AggregateFast, AggregateFastElectra} from "./attestationPool.js";
 
+/** From https://eips.ethereum.org/EIPS/eip-8560#constants */
+const MAX_ATTESTER_SLASHING_INDICES = 1;
+
+export function exceedsAttesterSlashingLimit(slashing: AttesterSlashing): boolean {
+  return (
+    slashing.attestation1.attestingIndices.length > MAX_ATTESTER_SLASHING_INDICES ||
+    slashing.attestation2.attestingIndices.length > MAX_ATTESTER_SLASHING_INDICES
+  );
+}
+
 export function getProposerSlashingSignatureDomain(
   config: BeaconConfig,
   stateSlot: Slot,
diff --git a/packages/beacon-node/src/chain/options.ts b/packages/beacon-node/src/chain/options.ts
index 18293ab50254..588c48d14352 100644
--- a/packages/beacon-node/src/chain/options.ts
+++ b/packages/beacon-node/src/chain/options.ts
@@ -41,6 +41,8 @@ export type IChainOptions = BlockProcessOpts &
     maxSkipSlots?: number;
     /** Do not produce proposer slashings from observed equivocations and do not include proposer slashings in produced blocks */
     disableProposerSlashings?: boolean;
+    /** From Gloas, limit the length of each index list in standalone and in-block attester slashings. */
+    limitAttesterSlashingIndices?: boolean;
     /** Ensure blobs returned by the execution engine are valid */
     sanityCheckExecutionEngineBlobs?: boolean;
     /** Max number of produced block roots (blinded or full) cached for broadcast validations */
@@ -122,6 +124,7 @@ export const defaultChainOptions: IChainOptions = {
   // for attestation validation, having this value ensures we don't have to regen states most of the time
   maxSkipSlots: 32,
   disableProposerSlashings: false,
+  limitAttesterSlashingIndices: true,
   // should be less than or equal to MIN_SIGNATURE_SETS_TO_BATCH_VERIFY
   minSameMessageSignatureSetsToBatch: 2,
   // as of Feb 2025, this option turned out to be very useful:
diff --git a/packages/beacon-node/src/chain/validation/attesterSlashing.ts b/packages/beacon-node/src/chain/validation/attesterSlashing.ts
index 928ae34a0891..6ee7f2bd2027 100644
--- a/packages/beacon-node/src/chain/validation/attesterSlashing.ts
+++ b/packages/beacon-node/src/chain/validation/attesterSlashing.ts
@@ -1,3 +1,4 @@
+import {isForkPostGloas} from "@lodestar/params";
 import {
   assertValidAttesterSlashing,
   getAttesterSlashableIndices,
@@ -7,7 +8,7 @@ import {
 import {AttesterSlashing, Domain} from "@lodestar/types";
 import {AttesterSlashingError, AttesterSlashingErrorCode, GossipAction} from "../errors/index.js";
 import {IBeaconChain} from "../index.js";
-import {getAttesterSlashingSignatureDomains} from "../opPools/utils.js";
+import {exceedsAttesterSlashingLimit, getAttesterSlashingSignatureDomains} from "../opPools/utils.js";
 
 export async function validateApiAttesterSlashing(
   chain: IBeaconChain,
@@ -29,6 +30,14 @@ export async function validateAttesterSlashing(
   attesterSlashing: AttesterSlashing,
   prioritizeBls = false
 ): Promise<[Domain, Domain]> {
+  if (
+    chain.opts.limitAttesterSlashingIndices &&
+    isForkPostGloas(chain.config.getForkName(chain.clock.currentSlot)) &&
+    exceedsAttesterSlashingLimit(attesterSlashing)
+  ) {
+    throw new AttesterSlashingError(GossipAction.IGNORE, {code: AttesterSlashingErrorCode.TOO_MANY_INDICES});
+  }
+
   // [IGNORE] At least one index in the intersection of the attesting indices of each attestation has not yet been seen
   // in any prior attester_slashing (i.e.
   //   attester_slashed_indices = set(attestation_1.attesting_indices).intersection(attestation_2.attesting_indices
diff --git a/packages/beacon-node/src/chain/validation/block.ts b/packages/beacon-node/src/chain/validation/block.ts
index e62d41ef4864..12c91922d199 100644
--- a/packages/beacon-node/src/chain/validation/block.ts
+++ b/packages/beacon-node/src/chain/validation/block.ts
@@ -14,6 +14,7 @@ import {RootHex, SignedBeaconBlock, deneb, gloas, isGloasBeaconBlock, ssz} from
 import {byteArrayEquals, sleep, toRootHex} from "@lodestar/utils";
 import {BlockErrorCode, BlockGossipError, GossipAction} from "../errors/index.js";
 import {IBeaconChain} from "../interface.js";
+import {exceedsAttesterSlashingLimit} from "../opPools/utils.js";
 import {RegenCaller} from "../regen/index.js";
 
 export type GossipBlockValidationResult = {
@@ -99,6 +100,14 @@ export async function validateGossipBlock(
     throw new BlockGossipError(GossipAction.IGNORE, {code: BlockErrorCode.ALREADY_KNOWN, root: blockRoot});
   }
 
+  if (
+    chain.opts.limitAttesterSlashingIndices &&
+    isForkPostGloas(fork) &&
+    block.body.attesterSlashings.some(exceedsAttesterSlashingLimit)
+  ) {
+    throw new BlockGossipError(GossipAction.REJECT, {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED});
+  }
+
   // [REJECT] The current finalized_checkpoint is an ancestor of block -- i.e.
   // get_ancestor(store, block.parent_root, compute_start_slot_at_epoch(store.finalized_checkpoint.epoch)) == store.finalized_checkpoint.root
   const parentRoot = toRootHex(block.parentRoot);
diff --git a/packages/beacon-node/src/sync/range/range.ts b/packages/beacon-node/src/sync/range/range.ts
index ead93322c20b..f2815994c072 100644
--- a/packages/beacon-node/src/sync/range/range.ts
+++ b/packages/beacon-node/src/sync/range/range.ts
@@ -290,6 +290,7 @@ export class RangeSync extends (EventEmitter as {new (): RangeSyncEmitter}) {
     const parentPayload = requests.parentPayloadRequest ? batch.getParentPayload() : undefined;
     const {result, warnings} = await downloadByRange({
       config: this.config,
+      limitAttesterSlashingIndices: this.chain.opts.limitAttesterSlashingIndices,
       network: this.network,
       logger: this.logger,
       peerIdStr: peer.peerId,
diff --git a/packages/beacon-node/src/sync/unknownBlock.ts b/packages/beacon-node/src/sync/unknownBlock.ts
index a610a061ed06..03fa1c36099a 100644
--- a/packages/beacon-node/src/sync/unknownBlock.ts
+++ b/packages/beacon-node/src/sync/unknownBlock.ts
@@ -1315,13 +1315,17 @@ export class BlockInputSync {
         return;
       }
 
-      if (
-        res.err instanceof DownloadByRootError &&
-        res.err.type.code === DownloadByRootErrorCode.BELOW_FINALIZED_SLOT
-      ) {
-        this.logger.debug("Downloaded block is before finalized slot", logCtx, res.err);
-        this.removeAllDescendants(block, DroppedItemReason.belowFinalized);
-        return;
+      if (res.err instanceof DownloadByRootError) {
+        switch (res.err.type.code) {
+          case DownloadByRootErrorCode.BELOW_FINALIZED_SLOT:
+            this.logger.debug("Downloaded block is before finalized slot", logCtx, res.err);
+            this.removeAllDescendants(block, DroppedItemReason.belowFinalized);
+            return;
+          case DownloadByRootErrorCode.SLASHING_LIMIT_EXCEEDED:
+            this.logger.debug("Downloaded block exceeds the attester slashing limit", logCtx, res.err);
+            this.removeAndBanAllDescendants(block, DroppedItemReason.invalidBlock);
+            return;
+        }
       }
 
       // The commitment count is part of the block root, unlike the signature, so no valid block has this root
@@ -2185,7 +2189,10 @@ export class BlockInputSync {
         if (e instanceof DownloadByRootError) {
           const errorCode = e.type.code;
           downloadByRootMetrics?.error.inc({code: errorCode, client: peerClient});
-          if (errorCode === DownloadByRootErrorCode.BELOW_FINALIZED_SLOT) {
+          if (
+            errorCode === DownloadByRootErrorCode.BELOW_FINALIZED_SLOT ||
+            errorCode === DownloadByRootErrorCode.SLASHING_LIMIT_EXCEEDED
+          ) {
             throw e;
           }
           // Low as in range sync, not Fatal as peers may serve unverified copies of a root with a bad signature
diff --git a/packages/beacon-node/src/sync/utils/downloadByRange.ts b/packages/beacon-node/src/sync/utils/downloadByRange.ts
index 15a9d94a6f3d..157ca916166c 100644
--- a/packages/beacon-node/src/sync/utils/downloadByRange.ts
+++ b/packages/beacon-node/src/sync/utils/downloadByRange.ts
@@ -26,6 +26,7 @@ import {LodestarError, Logger, byteArrayEquals, fromHex, prettyPrintIndices, toR
 import {BlockInputSource, DAType, IBlockInput, isBlockInputColumns} from "../../chain/blocks/blockInput/index.js";
 import {PayloadEnvelopeInput} from "../../chain/blocks/payloadEnvelopeInput/payloadEnvelopeInput.js";
 import {PayloadEnvelopeInputSource} from "../../chain/blocks/payloadEnvelopeInput/types.js";
+import {exceedsAttesterSlashingLimit} from "../../chain/opPools/utils.js";
 import {SeenBlockInput} from "../../chain/seenCache/seenGossipBlockInput.js";
 import {SeenPayloadEnvelopeInput} from "../../chain/seenCache/seenPayloadEnvelopeInput.js";
 import {
@@ -77,6 +78,7 @@ export type DownloadByRangeResponses = {
 
 export type DownloadAndCacheByRangeProps = DownloadByRangeRequests & {
   config: ChainForkConfig;
+  limitAttesterSlashingIndices?: boolean;
   network: INetwork;
   logger: Logger;
   peerIdStr: string;
@@ -312,6 +314,7 @@ export function cacheByRangeResponses({
 
 export async function downloadByRange({
   config,
+  limitAttesterSlashingIndices,
   network,
   peerIdStr,
   batchBlocks,
@@ -349,6 +352,7 @@ export async function downloadByRange({
 
   return validateResponses({
     config,
+    limitAttesterSlashingIndices,
     batchBlocks,
     blocksRequest,
     columnsRequest,
@@ -443,6 +447,7 @@ export async function requestByRange({
  */
 export async function validateResponses({
   config,
+  limitAttesterSlashingIndices,
   batchBlocks,
   blocksRequest,
   columnsRequest,
@@ -457,6 +462,7 @@ export async function validateResponses({
 }: DownloadByRangeRequests &
   DownloadByRangeResponses & {
     config: ChainForkConfig;
+    limitAttesterSlashingIndices?: boolean;
     batchBlocks?: IBlockInput[];
     parentPayload?: ParentPayload;
     peerDasMetrics?: BeaconMetrics["peerDas"] | null;
@@ -488,7 +494,7 @@ export async function validateResponses({
   let warnings: DownloadByRangeError[] | null = null;
 
   if (blocksRequest) {
-    const result = validateBlockByRangeResponse(config, blocksRequest, blocks ?? []);
+    const result = validateBlockByRangeResponse(config, blocksRequest, blocks ?? [], limitAttesterSlashingIndices);
     if (result.warnings?.length) {
       warnings = result.warnings;
     }
@@ -650,7 +656,8 @@ async function validateParentPayloadColumns(
 export function validateBlockByRangeResponse(
   config: ChainForkConfig,
   blocksRequest: phase0.BeaconBlocksByRangeRequest,
-  blocks: SignedBeaconBlock[]
+  blocks: SignedBeaconBlock[],
+  limitAttesterSlashingIndices = true
 ): WarnResult<ValidatedBlock[], DownloadByRangeError> {
   const {startSlot, count} = blocksRequest;
 
@@ -715,6 +722,13 @@ export function validateBlockByRangeResponse(
     const block = blocks[i];
     const slot = block.message.slot;
     const fork = config.getForkName(slot);
+    if (
+      limitAttesterSlashingIndices &&
+      isForkPostGloas(fork) &&
+      block.message.body.attesterSlashings.some(exceedsAttesterSlashingLimit)
+    ) {
+      throw new DownloadByRangeError({code: DownloadByRangeErrorCode.SLASHING_LIMIT_EXCEEDED, slot});
+    }
     if (isForkPostDeneb(fork)) {
       const count = getBlobKzgCommitments(fork, block as SignedBeaconBlock<ForkPostDeneb>).length;
       const limit = config.getMaxBlobsPerBlock(computeEpochAtSlot(slot));
@@ -1051,6 +1065,7 @@ export enum DownloadByRangeErrorCode {
   PARENT_ROOT_MISMATCH = "DOWNLOAD_BY_RANGE_ERROR_PARENT_ROOT_MISMATCH",
   EXTRA_BLOCKS = "DOWNLOAD_BY_RANGE_ERROR_EXTRA_BLOCKS",
   TOO_MANY_KZG_COMMITMENTS = "DOWNLOAD_BY_RANGE_ERROR_TOO_MANY_KZG_COMMITMENTS",
+  SLASHING_LIMIT_EXCEEDED = "DOWNLOAD_BY_RANGE_ERROR_SLASHING_LIMIT_EXCEEDED",
   OUT_OF_RANGE_BLOCKS = "DOWNLOAD_BY_RANGE_OUT_OF_RANGE_BLOCKS",
   OUT_OF_ORDER_BLOCKS = "DOWNLOAD_BY_RANGE_OUT_OF_ORDER_BLOCKS",
 
@@ -1103,6 +1118,10 @@ export type DownloadByRangeErrorType =
       code: DownloadByRangeErrorCode.OUT_OF_RANGE_BLOCKS;
       slot: number;
     }
+  | {
+      code: DownloadByRangeErrorCode.SLASHING_LIMIT_EXCEEDED;
+      slot: number;
+    }
   | {
       code: DownloadByRangeErrorCode.MISMATCH_BLOCK_FORK;
       slot: number;
diff --git a/packages/beacon-node/src/sync/utils/downloadByRoot.ts b/packages/beacon-node/src/sync/utils/downloadByRoot.ts
index cbc849c34696..2ca56472658c 100644
--- a/packages/beacon-node/src/sync/utils/downloadByRoot.ts
+++ b/packages/beacon-node/src/sync/utils/downloadByRoot.ts
@@ -16,6 +16,7 @@ import {BlockInputSource, IBlockInput} from "../../chain/blocks/blockInput/types
 import {PayloadEnvelopeInputSource} from "../../chain/blocks/payloadEnvelopeInput/index.js";
 import {ChainEventEmitter} from "../../chain/emitter.js";
 import {IBeaconChain} from "../../chain/interface.js";
+import {exceedsAttesterSlashingLimit} from "../../chain/opPools/utils.js";
 import {validateFuluBlockDataColumnSidecars} from "../../chain/validation/dataColumnSidecar.js";
 import {INetwork} from "../../network/interface.js";
 import {PeerSyncMeta} from "../../network/peers/peersData.js";
@@ -302,6 +303,18 @@ export async function fetchAndValidateBlock({
       blockRoot: blockRootHex,
     });
   }
+  if (
+    chain.opts.limitAttesterSlashingIndices &&
+    isForkPostGloas(config.getForkName(slot)) &&
+    block.message.body.attesterSlashings.some(exceedsAttesterSlashingLimit)
+  ) {
+    throw new DownloadByRootError({
+      code: DownloadByRootErrorCode.SLASHING_LIMIT_EXCEEDED,
+      peer: prettyPrintPeerIdStr(peerIdStr),
+      slot,
+      blockRoot: blockRootHex,
+    });
+  }
   if (proposerIndex >= chain.pubkeyCache.size) {
     throw new DownloadByRootError({
       code: DownloadByRootErrorCode.UNKNOWN_PROPOSER,
@@ -445,6 +458,7 @@ export enum DownloadByRootErrorCode {
   MISSING_BLOCK_RESPONSE = "DOWNLOAD_BY_ROOT_ERROR_MISSING_BLOCK_RESPONSE",
   MISSING_COLUMN_RESPONSE = "DOWNLOAD_BY_ROOT_ERROR_MISSING_COLUMN_RESPONSE",
   BELOW_FINALIZED_SLOT = "DOWNLOAD_BY_ROOT_ERROR_BELOW_FINALIZED_SLOT",
+  SLASHING_LIMIT_EXCEEDED = "DOWNLOAD_BY_ROOT_ERROR_SLASHING_LIMIT_EXCEEDED",
   UNKNOWN_PROPOSER = "DOWNLOAD_BY_ROOT_ERROR_UNKNOWN_PROPOSER",
   PROPOSAL_SIGNATURE_INVALID = "DOWNLOAD_BY_ROOT_ERROR_PROPOSAL_SIGNATURE_INVALID",
   TOO_MANY_KZG_COMMITMENTS = "DOWNLOAD_BY_ROOT_ERROR_TOO_MANY_KZG_COMMITMENTS",
@@ -518,6 +532,12 @@ export type DownloadByRootErrorType =
       slot: Slot;
       blockRoot: string;
     }
+  | {
+      code: DownloadByRootErrorCode.SLASHING_LIMIT_EXCEEDED;
+      peer: string;
+      slot: Slot;
+      blockRoot: string;
+    }
   | {
       code: DownloadByRootErrorCode.TOO_MANY_KZG_COMMITMENTS;
       peer: string;
diff --git a/packages/beacon-node/test/spec/utils/forkChoiceTestRunner.ts b/packages/beacon-node/test/spec/utils/forkChoiceTestRunner.ts
index 845401624b63..b52af078ee4c 100644
--- a/packages/beacon-node/test/spec/utils/forkChoiceTestRunner.ts
+++ b/packages/beacon-node/test/spec/utils/forkChoiceTestRunner.ts
@@ -126,6 +126,8 @@ export const forkChoiceTestRunner =
         const chain = new BeaconChain(
           {
             ...defaultChainOptions,
+            // Disable non-spec attester slashing limit for conformance tests
+            limitAttesterSlashingIndices: false,
             // Do not start workers
             blsVerifyAllMainThread: true,
             // Do not run any archiver tasks
diff --git a/packages/beacon-node/test/spec/utils/gossipValidation.ts b/packages/beacon-node/test/spec/utils/gossipValidation.ts
index 35dfad2ab853..bd405486b4f9 100644
--- a/packages/beacon-node/test/spec/utils/gossipValidation.ts
+++ b/packages/beacon-node/test/spec/utils/gossipValidation.ts
@@ -430,6 +430,8 @@ export async function runGossipValidationTest(
       ...defaultChainOptions,
       // Disable non-spec maxSkipSlots check for conformance tests
       maxSkipSlots: undefined,
+      // Disable non-spec attester slashing limit for conformance tests
+      limitAttesterSlashingIndices: false,
       blsVerifyAllMainThread: true,
       disableArchiveOnCheckpoint: true,
       disableLightClientServerOnImportBlockHead: true,
diff --git a/packages/beacon-node/test/unit/chain/blocks/verifyBlock.test.ts b/packages/beacon-node/test/unit/chain/blocks/verifyBlock.test.ts
index c515c8bb29b6..46f75d5eef50 100644
--- a/packages/beacon-node/test/unit/chain/blocks/verifyBlock.test.ts
+++ b/packages/beacon-node/test/unit/chain/blocks/verifyBlock.test.ts
@@ -7,7 +7,7 @@ import {ForkName} from "@lodestar/params";
 import {DataAvailabilityStatus, EpochShuffling, IBeaconStateView} from "@lodestar/state-transition";
 import {ssz} from "@lodestar/types";
 import {toRootHex} from "@lodestar/utils";
-import {BlockInputNoData} from "../../../../src/chain/blocks/blockInput/blockInput.js";
+import {BlockInputNoData, BlockInputPreData} from "../../../../src/chain/blocks/blockInput/blockInput.js";
 import {BlockInputSource} from "../../../../src/chain/blocks/blockInput/types.js";
 import {PayloadEnvelopeInput} from "../../../../src/chain/blocks/payloadEnvelopeInput/payloadEnvelopeInput.js";
 import {PayloadEnvelopeInputSource} from "../../../../src/chain/blocks/payloadEnvelopeInput/types.js";
@@ -15,6 +15,7 @@ import {verifyBlocksInEpoch} from "../../../../src/chain/blocks/verifyBlock.js";
 import {verifyBlocksExecutionPayload} from "../../../../src/chain/blocks/verifyBlocksExecutionPayloads.js";
 import {verifyBlocksSignatures} from "../../../../src/chain/blocks/verifyBlocksSignatures.js";
 import {verifyBlocksStateTransitionOnly} from "../../../../src/chain/blocks/verifyBlocksStateTransitionOnly.js";
+import {BlockErrorCode} from "../../../../src/chain/errors/index.js";
 import {SeenBlockProposers} from "../../../../src/chain/seenCache/seenBlockProposers.js";
 import {getMockedBeaconChain} from "../../../mocks/mockedBeaconChain.js";
 import {generateProtoBlock} from "../../../utils/typeGenerator.js";
@@ -28,6 +29,61 @@ describe("chain / blocks / verifyBlocksInEpoch", () => {
     vi.clearAllMocks();
   });
 
+  it("checks even later Gloas blocks of a segment for oversized attestations before BLS verification", async () => {
+    const config = createChainForkConfig({...configDef, FULU_FORK_EPOCH: 0, GLOAS_FORK_EPOCH: 0});
+    const chain = getMockedBeaconChain({config});
+    chain.opts.limitAttesterSlashingIndices = true;
+    const blocks = [1, 2].map((slot) => {
+      const block = ssz.gloas.SignedBeaconBlock.defaultValue();
+      block.message.slot = slot;
+      if (slot === 2) {
+        const slashing = ssz.gloas.AttesterSlashing.defaultValue();
+        slashing.attestation1.attestingIndices = [0, 1];
+        slashing.attestation2.attestingIndices = [0];
+        block.message.body.attesterSlashings = [slashing];
+      }
+      return BlockInputNoData.createFromBlock({
+        block,
+        blockRootHex: toRootHex(ssz.gloas.BeaconBlock.hashTreeRoot(block.message)),
+        forkName: ForkName.gloas,
+        daOutOfRange: false,
+        source: BlockInputSource.byRange,
+        seenTimestampSec: 0,
+      });
+    });
+    await expect(
+      verifyBlocksInEpoch.call(chain, generateProtoBlock({slot: 0}), blocks, null, {})
+    ).rejects.toMatchObject({
+      type: {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED},
+      signedBlock: blocks[1].getBlock(),
+    });
+    expect(chain.regen.getPreState).not.toHaveBeenCalled();
+    expect(verifyBlocksSignatures).not.toHaveBeenCalled();
+  });
+
+  it("does not limit attester slashing indices before Gloas", async () => {
+    const chain = getMockedBeaconChain();
+    chain.opts.limitAttesterSlashingIndices = true;
+    const block = ssz.electra.SignedBeaconBlock.defaultValue();
+    block.message.slot = 1;
+    const slashing = ssz.electra.AttesterSlashing.defaultValue();
+    slashing.attestation1.attestingIndices = [0, 1];
+    slashing.attestation2.attestingIndices = [0];
+    block.message.body.attesterSlashings = [slashing];
+    const blockInput = BlockInputPreData.createFromBlock({
+      block,
+      blockRootHex: toRootHex(ssz.electra.BeaconBlock.hashTreeRoot(block.message)),
+      forkName: ForkName.electra,
+      daOutOfRange: true,
+      source: BlockInputSource.byRange,
+      seenTimestampSec: 0,
+    });
+    await expect(
+      verifyBlocksInEpoch.call(chain, generateProtoBlock({slot: 0}), [blockInput], null, {})
+    ).rejects.not.toMatchObject({type: {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED}});
+    expect(chain.regen.getPreState).toHaveBeenCalled();
+  });
+
   it.each([
     {
       name: "does not verify DA for an empty Gloas payload slot",
diff --git a/packages/beacon-node/test/unit/chain/opPools/opPool.test.ts b/packages/beacon-node/test/unit/chain/opPools/opPool.test.ts
index 0b9590f6f299..bb71f1218e50 100644
--- a/packages/beacon-node/test/unit/chain/opPools/opPool.test.ts
+++ b/packages/beacon-node/test/unit/chain/opPools/opPool.test.ts
@@ -17,6 +17,7 @@ import {phase0, ssz} from "@lodestar/types";
 import {BlsSingleThreadVerifier} from "../../../../src/chain/bls/singleThread.js";
 import {BlockType} from "../../../../src/chain/interface.js";
 import {OpPool} from "../../../../src/chain/opPools/opPool.js";
+import {getAttesterSlashingSignatureDomains} from "../../../../src/chain/opPools/utils.js";
 import {validateGossipAttesterSlashing} from "../../../../src/chain/validation/attesterSlashing.js";
 import {validateGossipProposerSlashing} from "../../../../src/chain/validation/proposerSlashing.js";
 import {getMockedBeaconChain} from "../../../mocks/mockedBeaconChain.js";
@@ -282,7 +283,7 @@ describe.each(forkTransitions)("slashing signature domains: $name", ({beaconConf
     attesterSlashing.attestation2.signature = aggregateSignatures(
       secretKeys.map((sk) => sk.sign(sets[1].signingRoot))
     ).toBytes();
-    const pool = new OpPool(beaconConfig);
+    const pool = new OpPool(beaconConfig, false);
     pool.insertProposerSlashing(proposerSlashing, await validateGossipProposerSlashing(chain, proposerSlashing));
     pool.insertAttesterSlashing(
       beaconConfig.getForkName(afterSlot),
@@ -296,6 +297,71 @@ describe.each(forkTransitions)("slashing signature domains: $name", ({beaconConf
   });
 });
 
+describe("slashing limits in block production", () => {
+  const indices = [0];
+  const oversized = [0, 1];
+
+  function insertAttesterSlashing(
+    pool: OpPool,
+    first: number[],
+    second: number[],
+    beaconConfig = config,
+    slot = beforeSlot
+  ) {
+    const slashing = ssz.electra.AttesterSlashing.defaultValue();
+    slashing.attestation1.attestingIndices = first;
+    slashing.attestation2.attestingIndices = second;
+    slashing.attestation2.data.beaconBlockRoot = Buffer.alloc(32, 1);
+    pool.insertAttesterSlashing(
+      beaconConfig.getForkName(slot),
+      slashing,
+      getAttesterSlashingSignatureDomains(beaconConfig, slot, slashing)
+    );
+    return slashing;
+  }
+
+  it.each([BlockType.Full, BlockType.Blinded])(
+    "skips either oversized list in a Gloas %s block and includes a single index",
+    (type) => {
+      const beaconConfig = forkTransitions[1].beaconConfig;
+      const state = makeState(afterSlot, beaconConfig);
+      vi.spyOn(state, "getValidator").mockReturnValue(state.getValidator(0));
+      const pool = new OpPool(beaconConfig, true);
+      insertAttesterSlashing(pool, oversized, [0], beaconConfig, afterSlot);
+      insertAttesterSlashing(pool, [0], oversized, beaconConfig, afterSlot);
+      const allowed = insertAttesterSlashing(pool, indices, indices, beaconConfig, afterSlot);
+      expect(pool.getSlashingsAndExits(state, type, null)[0]).toEqual([allowed]);
+    }
+  );
+
+  it("includes an oversized list before Gloas", () => {
+    const beaconConfig = forkTransitions[1].beaconConfig;
+    const state = makeState(beforeSlot, beaconConfig);
+    vi.spyOn(state, "getValidator").mockReturnValue(state.getValidator(0));
+    const pool = new OpPool(beaconConfig, true);
+    const slashing = insertAttesterSlashing(pool, oversized, indices, beaconConfig);
+    expect(pool.getSlashingsAndExits(state, BlockType.Full, null)[0]).toEqual([slashing]);
+  });
+
+  it("includes two proofs of distinct validators before Electra", () => {
+    const state = makeState(beforeSlot);
+    vi.spyOn(state, "getValidator").mockReturnValue(state.getValidator(0));
+    const pool = new OpPool(config, true);
+    const first = insertAttesterSlashing(pool, indices, indices);
+    const second = insertAttesterSlashing(pool, [1], [1]);
+    expect(pool.getSlashingsAndExits(state, BlockType.Full, null)[0]).toEqual([first, second]);
+  });
+
+  it("can propose an oversized attestation when the policy is disabled", () => {
+    const beaconConfig = forkTransitions[1].beaconConfig;
+    const state = makeState(afterSlot, beaconConfig);
+    vi.spyOn(state, "getValidator").mockReturnValue(state.getValidator(0));
+    const pool = new OpPool(beaconConfig, false);
+    const large = insertAttesterSlashing(pool, oversized, indices, beaconConfig, afterSlot);
+    expect(pool.getSlashingsAndExits(state, BlockType.Full, null)[0]).toEqual([large]);
+  });
+});
+
 describe("slashing verification context", () => {
   it("excludes slashings for pre-fork messages after a second fork changes their domains", async () => {
     const chain = makeChain(makeState(beforeSlot));
diff --git a/packages/beacon-node/test/unit/chain/validation/attesterSlashing.test.ts b/packages/beacon-node/test/unit/chain/validation/attesterSlashing.test.ts
index 4dbbcdd98cb0..70bc61fa08e8 100644
--- a/packages/beacon-node/test/unit/chain/validation/attesterSlashing.test.ts
+++ b/packages/beacon-node/test/unit/chain/validation/attesterSlashing.test.ts
@@ -1,10 +1,15 @@
-import {afterEach, beforeEach, describe, it, vi} from "vitest";
+import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
 import {createBeaconConfig} from "@lodestar/config";
 import {chainConfig as chainConfigDef} from "@lodestar/config/default";
+import {ForkName} from "@lodestar/params";
 import {BeaconStateView} from "@lodestar/state-transition";
 import {phase0, ssz} from "@lodestar/types";
 import {AttesterSlashingErrorCode} from "../../../../src/chain/errors/attesterSlashingError.js";
-import {validateGossipAttesterSlashing} from "../../../../src/chain/validation/attesterSlashing.js";
+import {GossipAction} from "../../../../src/chain/errors/gossipValidation.js";
+import {
+  validateApiAttesterSlashing,
+  validateGossipAttesterSlashing,
+} from "../../../../src/chain/validation/attesterSlashing.js";
 import {MockedBeaconChain, getMockedBeaconChain} from "../../../mocks/mockedBeaconChain.js";
 import {expectRejectedWithLodestarError} from "../../../utils/errors.js";
 import {generateCachedState} from "../../../utils/state.js";
@@ -28,6 +33,24 @@ describe("GossipMessageValidator", () => {
   });
 
   describe("validate attester slashing", () => {
+    it.each([validateGossipAttesterSlashing, validateApiAttesterSlashing])(
+      "%p ignores an oversized proof from Gloas before touching the seen cache or verifying signatures",
+      async (validate) => {
+        chainStub.opts.limitAttesterSlashingIndices = true;
+        vi.spyOn(chainStub.config, "getForkName").mockReturnValue(ForkName.gloas);
+        const slashing = ssz.electra.AttesterSlashing.defaultValue();
+        slashing.attestation1.attestingIndices = [0];
+        slashing.attestation2.attestingIndices = [0, 1];
+
+        await expect(validate(chainStub, slashing)).rejects.toMatchObject({
+          action: GossipAction.IGNORE,
+          type: {code: AttesterSlashingErrorCode.TOO_MANY_INDICES},
+        });
+        expect(opPool.hasSeenAttesterSlashing).not.toHaveBeenCalled();
+        expect(chainStub.bls.verifySignatureSets).not.toHaveBeenCalled();
+      }
+    );
+
     it("should return invalid attester slashing - already exisits", async () => {
       const attesterSlashing = ssz.phase0.AttesterSlashing.defaultValue();
       opPool.hasSeenAttesterSlashing.mockReturnValue(true);
diff --git a/packages/beacon-node/test/unit/chain/validation/block.test.ts b/packages/beacon-node/test/unit/chain/validation/block.test.ts
index 0fe9625eb207..d5f6ef1f3c5e 100644
--- a/packages/beacon-node/test/unit/chain/validation/block.test.ts
+++ b/packages/beacon-node/test/unit/chain/validation/block.test.ts
@@ -80,6 +80,22 @@ describe("gossip block validation", () => {
     setupChain();
   });
 
+  it("rejects a Gloas block containing an oversized attester slashing", async () => {
+    setupChain(gloasConfig);
+    chain.opts.limitAttesterSlashingIndices = true;
+    const block = ssz.gloas.SignedBeaconBlock.defaultValue();
+    block.message.slot = clockSlot;
+    const slashing = ssz.gloas.AttesterSlashing.defaultValue();
+    slashing.attestation1.attestingIndices = [0];
+    slashing.attestation2.attestingIndices = [0, 1];
+    block.message.body.attesterSlashings = [slashing];
+
+    await expect(validateGossipBlock(gloasConfig, chain, block, ForkName.gloas)).rejects.toMatchObject({
+      action: GossipAction.REJECT,
+      type: {code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED},
+    });
+  });
+
   it("FUTURE_SLOT", async () => {
     // Set the block slot to after the current clock
     const signedBlock = {signature, message: {...block, slot: clockSlot + 1}};
diff --git a/packages/beacon-node/test/unit/network/processor/gossipValidatorFn.test.ts b/packages/beacon-node/test/unit/network/processor/gossipValidatorFn.test.ts
index d0839f88374d..d88ab415222b 100644
--- a/packages/beacon-node/test/unit/network/processor/gossipValidatorFn.test.ts
+++ b/packages/beacon-node/test/unit/network/processor/gossipValidatorFn.test.ts
@@ -108,6 +108,7 @@ describe("unknown parent gossip block", () => {
     emitter.on(ChainEvent.blockUnknownParent, onUnknownParent);
     const chain = {
       config,
+      opts: {},
       clock: new ClockStopped(1),
       forkChoice: {
         getFinalizedCheckpoint: () => ({epoch: 0}),
diff --git a/packages/beacon-node/test/unit/sync/range/batch.test.ts b/packages/beacon-node/test/unit/sync/range/batch.test.ts
index ec5a66f264f9..0e0255e8d079 100644
--- a/packages/beacon-node/test/unit/sync/range/batch.test.ts
+++ b/packages/beacon-node/test/unit/sync/range/batch.test.ts
@@ -944,6 +944,16 @@ describe("sync / range / batch", async () => {
         expect(batch.getFailedPeers()).not.toContain(peer);
       });
 
+      it("does not blame the peer when local slashing policy prevents import", () => {
+        const batch = downloadedBatch();
+        batch.startProcessing();
+        batch.processingError(blockError({code: BlockErrorCode.SLASHING_LIMIT_EXCEEDED}));
+
+        expect(batch.failedProcessingAttempts).toHaveLength(1);
+        expect(batch.getPeerAttributableAttempts()).toEqual([]);
+        expect(batch.getFailedPeers()).not.toContain(peer);
+      });
+
       it("PARENT_BLOCK_UNKNOWN (segment-boundary gap) => failedProcessingAttempts, NOT peer attributable", () => {
         const batch = downloadedBatch();
         batch.startProcessing();
diff --git a/packages/beacon-node/test/unit/sync/unknownBlock.test.ts b/packages/beacon-node/test/unit/sync/unknownBlock.test.ts
index 3fcb594d1244..a6d2e8ddf5ae 100644
--- a/packages/beacon-node/test/unit/sync/unknownBlock.test.ts
+++ b/packages/beacon-node/test/unit/sync/unknownBlock.test.ts
@@ -38,6 +38,7 @@ import {
 } from "../../../src/chain/errors/executionPayloadEnvelope.js";
 import {GossipAction} from "../../../src/chain/errors/gossipValidation.js";
 import {ChainEvent, ChainEventEmitter, IBeaconChain} from "../../../src/chain/index.js";
+import {defaultChainOptions} from "../../../src/chain/options.js";
 import {SeenBlockProposers} from "../../../src/chain/seenCache/seenBlockProposers.js";
 import {SeenBlockInput} from "../../../src/chain/seenCache/seenGossipBlockInput.js";
 import {validateGloasBlockDataColumnSidecars} from "../../../src/chain/validation/dataColumnSidecar.js";
@@ -464,6 +465,7 @@ describe("sync by UnknownBlockSync", {timeout: 20_000}, () => {
         clock: new ClockStopped(0),
         forkChoice: forkChoice as IForkChoice,
         genesisTime: 0,
+        opts: defaultChainOptions,
         pubkeyCache,
         custodyConfig: {sampledColumns: [], custodyColumns: []} as unknown as CustodyConfig,
         processBlock: async (blockInput, opts) => {
@@ -738,6 +740,7 @@ describe("UnknownBlockSync", () => {
             getFinalizedBlock: vi.fn().mockReturnValue({slot: 0} as ProtoBlock),
           } as unknown as IForkChoice,
           genesisTime: 0,
+          opts: defaultChainOptions,
           pubkeyCache,
           custodyConfig: {sampledColumns: [], custodyColumns: []} as unknown as CustodyConfig,
           processBlock,
@@ -1326,13 +1329,18 @@ describe("UnknownBlockSync", () => {
       return toRootHex(ssz.phase0.BeaconBlock.hashTreeRoot(block.message));
     }
 
-    function setupSignatureTest(servedBlocks: Map<PeerIdStr, phase0.SignedBeaconBlock[]>, finalizedSlot = 0) {
+    function setupSignatureTest(
+      servedBlocks: Map<PeerIdStr, phase0.SignedBeaconBlock[]>,
+      finalizedSlot = 0,
+      limitAttesterSlashingIndices = false,
+      config = sigConfig
+    ) {
       const emitter = new ChainEventEmitter();
       const networkEvents = new NetworkEventBus();
       const clock = new ClockStopped(1);
       const custodyConfig = {sampledColumns: [], custodyColumns: []} as unknown as CustodyConfig;
       const seenBlockInputCache = new SeenBlockInput({
-        config: sigConfig,
+        config,
         custodyConfig,
         clock,
         chainEvents: emitter,
@@ -1364,7 +1372,7 @@ describe("UnknownBlockSync", () => {
       } as unknown as INetwork;
 
       const chainForTest = {
-        config: sigConfig,
+        config,
         emitter,
         clock,
         genesisTime: 0,
@@ -1376,6 +1384,7 @@ describe("UnknownBlockSync", () => {
         } as unknown as IForkChoice,
         custodyConfig,
         processBlock,
+        opts: {...defaultChainOptions, limitAttesterSlashingIndices},
         pubkeyCache,
         bls,
         seenBlockInputCache,
@@ -1388,7 +1397,7 @@ describe("UnknownBlockSync", () => {
         } as unknown as IBeaconChain["seenPayloadEnvelopeInputCache"],
       } as unknown as IBeaconChain;
 
-      const svc = new BlockInputSync(sigConfig, network, chainForTest, logger, null, defaultSyncOptions);
+      const svc = new BlockInputSync(config, network, chainForTest, logger, null, defaultSyncOptions);
       svc.subscribeToNetwork();
       const connect = (peer: PeerIdStr): void => {
         connectedPeers.add(peer);
@@ -1492,6 +1501,43 @@ describe("UnknownBlockSync", () => {
       }
     });
 
+    it("drops a Gloas block with an oversized slashing by root without retrying or reporting the peer", async () => {
+      const gloasConfig = createBeaconConfig(
+        {...minimalConfig, FULU_FORK_EPOCH: 0, GLOAS_FORK_EPOCH: 0},
+        Buffer.alloc(32, 0x01)
+      );
+      const peer = await getRandPeerIdStr();
+      const block = ssz.gloas.SignedBeaconBlock.defaultValue();
+      block.message.slot = 1;
+      block.message.parentRoot = parentRoot;
+      const slashing = ssz.gloas.AttesterSlashing.defaultValue();
+      slashing.attestation1.attestingIndices = [0, 1];
+      block.message.body.attesterSlashings = [slashing];
+      const rootHex = toRootHex(ssz.gloas.BeaconBlock.hashTreeRoot(block.message));
+      const {svc, connect, emitter, pendingBlocks, processBlock, reportPeer, sendBeaconBlocksByRoot, bls} =
+        setupSignatureTest(new Map(), 0, true, gloasConfig);
+      sendBeaconBlocksByRoot.mockResolvedValue([block]);
+      const verifySignatureSets = vi.spyOn(bls, "verifySignatureSets");
+
+      try {
+        connect(peer);
+        emitter.emit(ChainEvent.unknownBlockRoot, {rootHex, peer, source: BlockInputSource.gossip});
+        await vi.advanceTimersByTimeAsync(1_000);
+        expect(sendBeaconBlocksByRoot).toHaveBeenCalledOnce();
+        expect(verifySignatureSets).not.toHaveBeenCalled();
+        expect(processBlock).not.toHaveBeenCalled();
+        expect(reportPeer).not.toHaveBeenCalled();
+        expect(pendingBlocks.has(rootHex)).toBe(false);
+
+        emitter.emit(ChainEvent.unknownBlockRoot, {rootHex, peer, source: BlockInputSource.gossip});
+        await vi.advanceTimersByTimeAsync(1_000);
+        expect(sendBeaconBlocksByRoot).toHaveBeenCalledOnce();
+        expect(pendingBlocks.has(rootHex)).toBe(false);
+      } finally {
+        svc.close();
+      }
+    });
+
     it("drops a block below the finalized slot, such as unsigned genesis, without reporting peers", async () => {
       const [honest, otherHonest] = await Promise.all([getRandPeerIdStr(), getRandPeerIdStr()]);
       const genesisBlock = ssz.phase0.SignedBeaconBlock.defaultValue();
@@ -1613,6 +1659,7 @@ describe("UnknownBlockSync", () => {
         } as unknown as IForkChoice,
         custodyConfig,
         processBlock,
+        opts: defaultChainOptions,
         pubkeyCache,
         bls,
         seenBlockInputCache,
@@ -1902,6 +1949,7 @@ describe("UnknownBlockSync", () => {
         } as unknown as IForkChoice,
         custodyConfig,
         processBlock,
+        opts: defaultChainOptions,
         pubkeyCache,
         bls: new BlsSingleThreadVerifier({metrics: null}),
         columnReconstructionTracker: {triggerColumnReconstruction},
@@ -2225,6 +2273,7 @@ describe("UnknownBlockSync", () => {
         custodyConfig,
         genesisTime: 0,
         metrics: null,
+        opts: defaultChainOptions,
         pubkeyCache,
         serializedCache: {delete: vi.fn()} as unknown as IBeaconChain["serializedCache"],
         getBlockByRoot: vi.fn().mockResolvedValue(null),
@@ -4870,6 +4919,7 @@ describe("UnknownBlockSync", () => {
       custodyConfig: {sampledColumns: [], custodyColumns: []} as unknown as CustodyConfig,
       genesisTime: 0,
       metrics: null,
+      opts: defaultChainOptions,
       pubkeyCache,
       processBlock,
       forkChoice: {
diff --git a/packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts b/packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts
index c0feaa9b9555..459eda832fac 100644
--- a/packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts
+++ b/packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts
@@ -440,6 +440,40 @@ describe("downloadByRange request errors", () => {
   });
 });
 
+describe("attester slashing limit", () => {
+  const gloasConfig = createChainForkConfig({FULU_FORK_EPOCH: 0, GLOAS_FORK_EPOCH: 0});
+
+  it.each([
+    {gloas: true, count: 1, enabled: true, accepted: true},
+    {gloas: true, count: 2, enabled: true, accepted: false},
+    {gloas: true, count: 2, enabled: false, accepted: true},
+    {gloas: false, count: 2, enabled: true, accepted: true},
+  ])(
+    "range response with $count indices, gloas=$gloas, flag=$enabled, accepted=$accepted",
+    async ({gloas, count, enabled, accepted}) => {
+      const block = (gloas ? ssz.gloas : ssz.phase0).SignedBeaconBlock.defaultValue();
+      const slashing = ssz.gloas.AttesterSlashing.defaultValue();
+      slashing.attestation2.attestingIndices = Array.from({length: count}, (_, i) => i);
+      block.message.body.attesterSlashings = [slashing];
+      const result = downloadByRange({
+        config: gloas ? gloasConfig : config,
+        limitAttesterSlashingIndices: enabled,
+        network: {sendBeaconBlocksByRange: async () => [block]} as Partial<INetwork> as INetwork,
+        logger: testLogger(),
+        peerIdStr: "peer",
+        blocksRequest: {startSlot: 0, count: 1, step: 1},
+      });
+      if (accepted) {
+        expect((await result).result.responses.validatedBlocks?.[0].block).toBe(block);
+      } else {
+        await expect(result).rejects.toMatchObject({
+          type: {code: DownloadByRangeErrorCode.SLASHING_LIMIT_EXCEEDED, slot: 0},
+        });
+      }
+    }
+  );
+});
+
 describe("block commitment limit", () => {
   const forkConfig = createChainForkConfig({
     FULU_FORK_EPOCH: 0,
diff --git a/packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts b/packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts
index 74536a837f43..9ce4a273082f 100644
--- a/packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts
+++ b/packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts
@@ -45,6 +45,7 @@ describe("downloadByRoot.ts", () => {
   function getChain(): IBeaconChain {
     return {
       config: beaconConfig,
+      opts: {},
       forkChoice: {getFinalizedBlock: () => ({slot: 0})},
       pubkeyCache,
       bls: new BlsSingleThreadVerifier({metrics: null}),
@@ -150,8 +151,14 @@ describe("downloadByRoot.ts", () => {
       ).rejects.toThrow(DownloadByRootError);
     });
 
-    it("should throw error when block root doesn't match requested root", async () => {
-      const {block} = generateSignedBlock(ForkName.capella);
+    it("checks the requested root before applying the attester slashing limit", async () => {
+      const block = ssz.gloas.SignedBeaconBlock.defaultValue();
+      block.message.slot = slots.gloas;
+      const slashing = ssz.gloas.AttesterSlashing.defaultValue();
+      slashing.attestation1.attestingIndices = [0, 1];
+      block.message.body.attesterSlashings = [slashing];
+      const chain = getChain();
+      chain.opts.limitAttesterSlashingIndices = true;
       network = {
         sendBeaconBlocksByRoot: vi.fn(() => [block]),
       } as unknown as INetwork;
@@ -161,12 +168,12 @@ describe("downloadByRoot.ts", () => {
       await expect(
         fetchAndValidateBlock({
           config,
-          chain: getChain(),
+          chain,
           network,
           peerIdStr,
           blockRoot: invalidRoot,
         })
-      ).rejects.toThrow(DownloadByRootError);
+      ).rejects.toMatchObject({type: {code: DownloadByRootErrorCode.MISMATCH_BLOCK_ROOT}});
     });
   });
 
diff --git a/packages/cli/src/options/beaconNodeOptions/chain.ts b/packages/cli/src/options/beaconNodeOptions/chain.ts
index 8dcfc9597b55..a292460492fc 100644
--- a/packages/cli/src/options/beaconNodeOptions/chain.ts
+++ b/packages/cli/src/options/beaconNodeOptions/chain.ts
@@ -28,6 +28,7 @@ export type ChainArgs = {
   "chain.fastConfirmation"?: boolean;
   "chain.maxSkipSlots"?: number;
   "chain.disableProposerSlashings"?: boolean;
+  "chain.limitAttesterSlashingIndices"?: boolean;
   emitPayloadAttributes?: boolean;
   "chain.minSameMessageSignatureSetsToBatch"?: number;
   "chain.maxShufflingCacheEpochs"?: number;
@@ -71,6 +72,7 @@ export function parseArgs(args: ChainArgs & CircuitBreakerArgs): IBeaconNodeOpti
     fastConfirmation: args["chain.fastConfirmation"],
     maxSkipSlots: args["chain.maxSkipSlots"],
     disableProposerSlashings: args["chain.disableProposerSlashings"],
+    limitAttesterSlashingIndices: args["chain.limitAttesterSlashingIndices"],
     emitPayloadAttributes: args.emitPayloadAttributes,
     minSameMessageSignatureSetsToBatch:
       args["chain.minSameMessageSignatureSetsToBatch"] ?? defaultOptions.chain.minSameMessageSignatureSetsToBatch,
@@ -272,6 +274,15 @@ Will double processing times. Use only for debugging purposes.",
     group: "chain",
   },
 
+  "chain.limitAttesterSlashingIndices": {
+    hidden: true,
+    type: "boolean",
+    description:
+      "From Gloas, ignore attester slashings with more than one index in either attestation on gossip, refuse them over the API, and skip them in proposals. Reject blocks containing them on gossip and refuse to import them. A node that disables this accepts blocks that other nodes reject.",
+    defaultDescription: String(defaultOptions.chain.limitAttesterSlashingIndices),
+    group: "chain",
+  },
+
   "chain.archiveStateEpochFrequency": {
     description:
       "Minimum number of epochs between archived states. When history is pruned (the default), archived states before the finalized epoch are removed, so this only controls how often the latest finalized state is persisted, and only for values below 32",
diff --git a/packages/cli/test/unit/options/beaconNodeOptions.test.ts b/packages/cli/test/unit/options/beaconNodeOptions.test.ts
index 8dad870ac3e0..e9fddc31dd01 100644
--- a/packages/cli/test/unit/options/beaconNodeOptions.test.ts
+++ b/packages/cli/test/unit/options/beaconNodeOptions.test.ts
@@ -84,6 +84,7 @@ describe("options / beaconNodeOptions", () => {
       suggestedFeeRecipient: "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
       "chain.maxSkipSlots": 100,
       "chain.disableProposerSlashings": true,
+      "chain.limitAttesterSlashingIndices": true,
       "chain.archiveStateEpochFrequency": 1024,
       "chain.minSameMessageSignatureSetsToBatch": 32,
       "chain.maxShufflingCacheEpochs": 100,
@@ -184,6 +185,7 @@ describe("options / beaconNodeOptions", () => {
         suggestedFeeRecipient: "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
         maxSkipSlots: 100,
         disableProposerSlashings: true,
+        limitAttesterSlashingIndices: true,
         archiveStateEpochFrequency: 1024,
         emitPayloadAttributes: false,
         minSameMessageSignatureSetsToBatch: 32,

```

Context metadata for this run:
- Reviewer: review-devils-advocate
- Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f

After finishing the review:
1) Write your full findings markdown to `~/.openclaw/workspace/notes/review-reports/pr-11076-review-devils-advocate.md`.
   - Preferred helper (avoids marker drift):
     `bash ~/.openclaw/workspace/scripts/review/write-review-artifact.sh --pr 11076 --agent review-devils-advocate --head-repo /home/openclaw/lodestar-review-11076 <<'EOF'
<findings markdown>
EOF`
   - Include the exact metadata line `Reviewer: review-devils-advocate` near the top of the artifact.
   - Include the exact metadata line `Reviewed commit: 9c6b76b51a349548589d0d253136f82e15630b3f` near the top of the artifact.
   - If there are no findings, write a short "No findings" report anyway.
2) In your final chat response, include the exact file path you wrote.
