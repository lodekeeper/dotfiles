# CODING_CONTEXT.md — Project Context for Sub-Agents

Hand this file to Codex CLI or Claude CLI when spawning implementation tasks.
It gives them enough context to work independently in a Lodestar worktree.

## Project: Lodestar

- **What:** Ethereum consensus client (beacon node + validator client)
- **Language:** TypeScript (strict mode)
- **Monorepo:** pnpm workspaces, ~20 packages
- **Runtime:** Node.js v24+
- **Key packages:**
  - `packages/beacon-node` — the beacon node (networking, sync, chain, API)
  - `packages/validator` — validator client
  - `packages/state-transition` — state transition logic (STF)
  - `packages/fork-choice` — fork choice implementation
  - `packages/types` — SSZ type definitions
  - `packages/params` — chain parameters/constants
  - `packages/cli` — CLI entry point
  - `packages/reqresp` — request/response protocol (libp2p)

## Build & Test Commands

```bash
# ALWAYS run from worktree root
source ~/.nvm/nvm.sh && nvm use 24

# Before pnpm in a reused worktree; stop if installed directories are shared/unverified
python3 ~/.openclaw/workspace/scripts/review/check-worktree-deps.py --repo "$PWD"

# Build (required before tests)
pnpm build

# Lint (biome — MANDATORY before every commit/push, fast check)
# ⚠️ DO NOT commit or push without passing lint! No exceptions.
python3 ~/.openclaw/workspace/scripts/review/check-lint-readiness.py --repo "$PWD"
pnpm lint

# Type check
pnpm check-types

# Unit tests (specific file)
pnpm vitest run --project unit <path/to/test.ts>

# Unit tests (specific package)
pnpm vitest run --project unit packages/<pkg>/test/unit/
```

Do not invoke pnpm if that check fails: even `pnpm vitest` can reconcile dependencies and prune a shared virtual store. Use an independently prepared worktree-local `node_modules`/virtual store; never link another checkout's `node_modules` or `.pnpm`. Rerun the check after setup changes, immediately before package-manager use. This is an opt-in installed-directory containment check, not dependency/version readiness or protection against later pnpm config overrides; normal package symlinks and the shared content-addressed store are outside its scope. Missing or unsupported metadata needs inspection, not an install/repair attempt. For an already validated test setup, a direct local Vitest JS entrypoint avoids pnpm's reconciliation path; it does not make shared dependencies isolated.

Before treating local lint as repository verification, inspect the lint-readiness JSON: it compares the declared/root-lockfile Biome metadata with the installed package version and root config bytes with HEAD. A stale version, changed config or unsupported input blocks that metadata check; intentional config changes need review, not automatic reversal. A reduced/compatibility config run is partial evidence, not a repository lint pass. This read-only helper does not execute lint or verify executable provenance, extended config packages, runtime, dependency containment or full CI parity; retain the actual repository lint command/result and relevant overrides. It grants no install or repair authority.

## Shared Verification Process Control

For authorized local verification stops/restarts, prefer the cancellation tool using the retained task-owned job/session handle. Otherwise establish ownership from the task's launch record, verify the exact PID's current start identity, command and workdir, and recheck immediately before signalling. Matching identity alone does not prove ownership. Never choose targets through broad process-name matching, `pkill`/`killall`, or an unverified process group. Group signalling requires verified task ownership of every affected member; otherwise leave processes untouched and report the blocker. This guidance grants no additional stopping or restart authority.

## Implementation Behavior Evidence

For behavior investigations and implementation-validation claims:

1. Name the evidence layer: dependency/library, target binding/component, application caller, or end-to-end. Record the target revision/diff, relevant local overrides and the dependency/version or artifact actually loaded; a library probe alone does not establish target-application behavior.
2. Before a behavior verdict, trace the relevant event-driven and timer/poll/retry entry points and their shared state, including registration/eligibility, cancellation and expiry. Record which delivery orders and recovery paths were source-traced and which were executed; qualify conclusions for relevant untraced paths.
3. For persisted or derived state changes, trace the relevant producers/initializers and consumers, including fresh/genesis initialization versus upgrade/reload paths where applicable. Choose narrow coverage for each materially distinct path and record paths not executed; transition-path coverage alone does not prove initialization correctness.
4. Run the narrowest check through the claimed target entry point. Retain the command, exit status, log, actual test counts where applicable, and the inputs/path exercised. State observed results separately from source-backed conclusions or inference. Component/caller execution and source tracing are not end-to-end runtime proof.
5. If the claimed target path cannot run within the authorized setup, record the blocker and untested scope explicitly and qualify the conclusion. This evidence requirement does not authorize dependency installs, live maintenance or task expansion.

For fork-dependent validation or signature-format changes, map materially distinct applicable ingress paths (e.g. gossip, by-root/range sync, API/local import), including restart/catch-up entry points, to their fork selection, verifier and signing context (e.g. domain, key and leaf index). Successful gossip or range sync does not establish by-root or import parity. Choose narrow checks for changed dispatch, valid/invalid inputs and relevant pre-fork behavior; trace how failures affect peer penalties and cache state. Record source-traced versus executed paths and untested scope. This requirement does not authorize live restarts, installs or task expansion.

For cache/resource lifecycle changes, trace from insertion/acquisition through relevant early returns, synchronous helper throws and awaited rejections, including work before explicit validation. Identify when ownership transfers to a downstream consumer and which path must release or retain the resource. Choose narrow coverage for materially distinct exceptional exits, handled/converted failures and successful handoffs where relevant; record unexecuted paths. Do not prescribe unconditional `finally` cleanup when handed-off work still owns or needs the resource.

For deferred or unknown-parent cache paths, trace applicable cheap structural/index and slot/time-window admission checks before native verification or retention, where those checks are semantically available. Authentication does not establish bounded cache admission. Reason about attacker-controlled slot/priority keys under the actual eviction ordering; choose narrow coverage for rejection of out-of-range input and retention of legitimate pending input. Record deferred checks and unexecuted paths explicitly.

Before deferring a behavioral failure as pre-existing or unrelated, reproduce it on a comparable baseline through the relevant target entry point, recording both revisions/diffs, relevant inputs and execution ordering, dependency/setup differences, and observed outcomes. Identical arguments or source shape, or library-only/mock evidence, do not establish equivalent baseline behavior. If a comparable baseline is infeasible, mark attribution unverified and record the blocker; this does not authorize setup changes or unrelated fixes.

For failure-scenario fixes, choose verification that reproduces the claimed trigger (e.g. a misbehaving peer or request race), not only healthy operation. Compare the baseline and changed revision with the same trigger and materially comparable configuration, retaining commands, inputs and observed failure/recovery outcomes. Happy-path finality alone does not establish that the failure path is fixed. When practical, verify the targeted regression check fails without the fix and passes with it. If the scenario or baseline cannot run in the authorized setup, record the blocker and untested scope; this requirement does not authorize a new devnet, disruptive traffic, installs or unrelated work.

For an A/B test of a state-dependent recovery path, identify upstream gates that can mask the changed decision (such as a preset-specific freshness window). Record the effective limit and the observed state after the trigger, not just the planned outage length or pre-trigger state. Check branch reachability in each arm with an internal state, reason or equivalent path-specific signal. If the external outcomes match but one arm is blocked by a different gate, report the comparison as inconclusive for the intended outcome. Adjust only the masking condition in a paired rerun that preserves the trigger, and report the original boundary result separately.

Before reporting an A/B event count (especially zero), verify collection for that metric in each arm and evaluation window. Record the expected streams, producer/process identity before and after restarts, collection exit codes, and a positive signal that the stream and parser work (such as a known fault marker or independently counted request). Check for dropped or truncated log windows. Missing, empty, unparseable, or incompletely collected streams are unassessed, not zero; unaffected metrics can still be reported with their own coverage. Keep the arm, collection, and analysis outcomes separate: a completion marker or zero exit alone does not establish valid observations. Replay a missing or empty stream and require the analysis to flag the affected metric instead of silently emitting a number.

For a slot-indexed REST A/B, enumerate the planned slots per arm and record the actual case reached, not just endpoint success counts. Compare both arms against the same canonical view: retain the head/finalized slot and root bracketing the capture, reconcile the per-slot reference results, and report any changed view or unmatched window. Classify each requested slot as present, confirmed absent, or unassessed. A failed, malformed, missing, or inconsistent reference response is unassessed, not absence; only interpret a negative response when its endpoint semantics and reference view establish that meaning. Check the target status and payload separately and reconcile all buckets to the planned denominator before reporting a pass. Replay an unexpected reference status (e.g. 503) and require the affected slot to be listed as unassessed rather than disappearing from the totals. Retain the tested builds and map distinct lookup paths (e.g. recent-cache boundary vs fallback) to observations or separate deterministic tests. This requirement does not authorize reruns or fleet changes.

For runtime-option or soak/benchmark claims, verify the actual launch path, executing runtime and version, relevant effective options and measured process/start identity. Corroborate runtime attribution with that process's executable path and available runtime-specific evidence (e.g. `process.versions.bun`); Node-compatible `process.version`, an unrelated `node -v`, or an image label alone is insufficient. Image/wrapper/deployment state alone is insufficient; failed/skipped tasks may leave restart handlers unapplied. Inspect only relevant non-secret settings, not broad environment dumps. If runtime attribution cannot be verified, mark it unknown; if activation is unverified, qualify the result. This check grants no restart or deployment authority.

## Benchmark Fixture Isolation

Before running a benchmark with generated inputs, trace setup helpers to their actual writable paths, including tracked fixtures and cache mounts. Use task-owned copies for anything that can be rewritten; seed baseline and changed runs independently from the same fixture state and record cold/warm conditions for timing comparisons. For a fixture-preservation claim, compare the targeted paths' existence and content hashes before and after, and check tracked changes against the starting state. Unknown write targets are a setup blocker, not a reason to run against a shared cache. Report named case results, the command exit and post-run reporting errors, and fixture changes separately. Do not silently restore or overwrite shared files to make a run look clean.

## Container Image / Deployment Evidence

Before claiming a container image contains a fix, record the intended repository/full source revision and required fix commits, build run/attempt and UTC observation. Retain the resolved index/manifest digest and task-relevant OS/architecture/variant child digests (or the single-platform manifest). Corroborate each platform's source revision with attributable build provenance and verify required-fix inclusion. A mutable tag, successful workflow, timestamp, label or digest alone does not establish source contents. Assess requested platforms separately: assert stale/mixed content only when demonstrated; missing provenance remains unknown. Preserve evidence references and observation times; re-resolve mutable tags for subsequent tag-based claims.

Before claiming deployment, corroborate each relevant node's actual running artifact/platform and container or process/start identity against the published artifact, using a verified mapping between digest types rather than assuming every image ID is a manifest digest. Runtime version/revision is corroborating evidence, not a substitute for artifact provenance. Keep source inclusion, registry publication, runtime activation and observed behavior/recovery as separate claims; a published fix is not a deployed fix, and activation alone does not prove recovery. State unverified nodes/platforms explicitly. Inspect only relevant non-secret metadata; this guidance grants no pull, container execution, rebuild, rollout or restart authority.

## Merge / Conflict / Rollback Evidence

Before resolving an upstream merge conflict, compare the merge base, pre-merge task head and incoming upstream revision, including the upstream change's purpose. Preserve task requirements while incorporating intentional upstream changes; do not select "ours" or "theirs" mechanically. Record the resolution rationale and run narrow affected-behavior checks on the resulting merge tree, retaining its revision/diff and results. Keep earlier verification attributed to its original tree, explicitly naming relevant suites not rerun. Recheck PR title, description and test claims against the resulting diff/head. This guidance does not grant merge, push or deployment authority.

Before a requested revert or rollback, read the current task head/diff and latest applicable owner/reviewer requirements. Map the unwanted behavior to exact hunks/commits; preserve still-required changes even when bundled with the rollback target. Inspect unfamiliar or parallel-worker changes before undoing them. Check the resulting tree/diff against those requirements and run narrow affected-behavior checks. Attribute earlier verification to its original tree and name relevant checks not rerun. Recheck PR title, description and test claims against the resulting diff/head. This guidance grants no additional write, push or deployment authority.

## Existing Test Coverage Before Adding Tests

Before adding or porting regression tests, especially a test-only PR, search the relevant existing Lodestar tests/harness and, for protocol behavior, the task-pinned upstream spec tests. Record matching named cases and the invariants/assertions they cover, with relevant fork/preset/runner and harness selection or skips. Distinguish source-level coverage from locally available fixtures and tests actually executed; stale or missing local fixtures do not establish that upstream coverage is absent, and a source case alone is not a passing-test claim.

Name the uncovered path/assertion or distinct implementation-layer regression value before adding another test. Prefer the upstream spec layer for protocol invariants and local tests for implementation-specific behavior when appropriate; overlap can be justified by a named layer-specific purpose. Preserve explicit owner requirements: surface apparent redundancy rather than silently dropping requested work. This check does not require broad suites or authorize fixture generation/installation or task expansion.

## Spec-Change Evidence

**Spec-reference anchor gate (Lodestar):** Before rewriting or moving a spec-quoted comment or anchored code, check the literal text and source path in `specrefs/`. Preserve registered `search:` anchors when the mapping still holds; if a mapping genuinely changes, update the corresponding reference with the code. Run the repo-pinned `ethspecify check --path=specrefs` from the exact task worktree using the same invocation as CI. Report this check separately from lint and runtime/spec-vector results: all can pass except the reference check when a matching line disappears.

For changes exercised by upstream spec fixtures, record the following in the task's tracker **while generating/installing fixtures and running tests**, before claiming spec compatibility:

1. Read the closest existing fork migration or implementation pattern first; record the reference and keep the change scoped to the requested behavior.
2. Pin the full `consensus-specs` revision. Save the actual generation command, working directory, preset/fork/runner/handler/case selection, source-tree clean/dirty status (preserve the patch and relevant untracked inputs if dirty), exit status and log. For downloaded fixtures, record the immutable bundle reference and checksum instead; an unproven source revision stays explicitly unknown.
3. Save a case-relative artifact inventory with per-file SHA256 hashes **outside the fixture root**, including YAML/config/metadata and SSZ inputs. Record how the selected fixtures were installed into the root consumed by Lodestar's harness; a separate generated directory is not evidence that Lodestar tested it.
4. Record the tested Lodestar HEAD **and** working-tree diff/harness overrides and relevant untracked test inputs. Run the narrowest relevant file/case selection, retaining the exact command, exit status and log. Report actual passed/failed/skipped counts, plus generated-case coverage and named fork/runner/handler/filter exclusions separately. Harness skips may hide whole fixture groups; a skipped-suite placeholder is not a count of skipped fixture cases. Preserve any local-only runner or unskip patch with the evidence without changing tracked skip policy unless requested.
5. Inspect representative fixture inputs and map materially changed input-dependent paths to named cases actually executed. Where relevant, distinguish valid nonempty inputs (e.g. transactions or `extra_data`) from empty/default inputs and rejected cases. Passing counts and a successful negative control establish only their exercised behavior, not coverage of other input paths. Record missing paths as untested; this evidence check does not expand the task into unsolicited fixture generation or implementation.
6. Link this evidence in the tracker/PR test summary and state the untested scope. A clean, fresh source cache (`generatedFixturesVerified=false`) proves prerequisites only; neither that cache nor a fixture hash inventory proves generator provenance, coverage or passing tests on its own. Do not reconstruct generation-time proof from later file timestamps or relabel an old run as a current one.

## Reset-Timed Configuration Evidence

For network configuration changes tied to a reset or activation:

1. Pin the upstream config revision and generated artifact, plus the intended network iteration and UTC reset/activation times. Record any normalization or combination of separate identity metadata and runtime parameters. Distinguish automatically rolling identity fields from static fork and blob schedules.
2. Check relevant prior/current/next iteration boundaries for both identity and fork/limit resolution. Record expected behavior and known incompatibilities separately. If pre-reset compatibility is deliberately out of scope, preserve its explicit merge/deployment restriction; do not call that incompatibility source-fixed or add an unrequested scheduler.
3. Record review readiness, merge safety and deployment safety separately in the tracker/PR, with their actual outstanding conditions. Passing CI or “ready for review” does not satisfy upstream-finalization, final-config-parity or reset-timing gates. Recheck applicable conditions using fresh read-only evidence before releasing a gate; merge/deploy only within authorization.

## Async Retry / Coalescing Evidence

When changing async request deduplication, retries or in-flight trigger handling:

1. Read the actual helper contract and callers. Promise fulfillment is not necessarily success: helpers may catch errors or resolve with null/missing/partial results. Identify the observable completion condition, not just `.catch()`.
2. Trace triggers before, during and after an in-flight request. Preserve still-actionable triggers with an eligibility-aware, bounded trailing retry where required; suppress redundant work after success, and honor retry limits, cancellation and terminal/stale-target guards.
3. Use controlled deferred promises to test event ordering without sleeps: start request A, deliver trigger B while A is pending, settle A, then assert required work and request counts. Cover relevant success, rejection and handled-miss/null paths, plus no-trigger, repeated-trigger and terminal-state cases.
4. For a race regression, verify the targeted test fails with the original behavior and passes with the fix when practical. Record the exact tested revision/diff, command and result; a test of a rejecting mock alone does not prove a helper's fulfilled-but-incomplete path.

## Storage Maintenance Evidence

For pruning, compaction or storage-latency changes:

1. Pin the backend/version, revision/diff, encoded range boundaries and operation being measured. A fulfilled maintenance API call or empty logical range does not prove physical reclamation or restored seek performance.
2. Reproduce the relevant retained-data state with the real backend. For the long-held-iterator deletion case, retain evidence that plain compaction leaves storage behind and the proposed rewrite removes it. Preserve live boundary/out-of-range records; use deterministic storage assertions, not wall-clock test thresholds.
3. For sentinel-based approaches, verify noncollision, range bounds, write/compact/delete ordering and cleanup. Bounds do not guarantee physical isolation: overlapping storage files may be rewritten. This guidance does not authorize live maintenance or prescribe sentinel use generally.
4. Record comparable before/after measurements of the same operation and range, distinguishing approximate range size from total filesystem size. Report startup latency, archive progress and API sync separately; none alone proves the others recovered.

## Review Suggestion Completeness

Before presenting a GitHub suggestion block as apply-ready, check its effect against the current head, including required imports, types, call-site changes and test expectations outside the selected hunk. Reserve suggestion blocks for self-contained changes. If dependent edits are needed, explain the complete change in prose or provide a complete patch only within existing authorization; put illustrative snippets in ordinary code fences labeled "not apply-as-is", not UI-applicable suggestion blocks.

Distinguish source-inspected completeness from an actually applied and tested patch. After a suggestion is applied or follow-up changes are pushed, verify the affected behavior/checks on the resulting head before renewing a verdict. Keep prior tests and review conclusions attributed to their original revision, and use CI Status Evidence below for current-head CI claims. This guidance grants no write or setup authority.

## CI Status Evidence

When reporting PR CI status or readiness:

1. Collect evidence for the current head: `python3 ~/.openclaw/workspace/scripts/github/check-pr-ci-evidence.py --repo <owner/repo> --pr <n> --expect-workflow "<exact task-relevant workflow name>"` (read-only GETs). Repeat `--expect-workflow` for each task-required workflow display name, not job labels; omitting expectations imposes no coverage requirement. The helper reconciles workflow runs, check runs and status contexts. Cite `headSha`/`observedAt`, the `nonGreen` links and requested `workflowCoverage` results. Exit 0 only means evidence was collected: read `verdict`. Exit 1 / `verdict: unknown` means evidence is incomplete, not green.
2. "0 failing checks" is not "CI green". `gh pr checks` and check-run rollups omit workflow runs that never started, e.g. fork-PR runs awaiting approval (`action_required`). Report `action_required`, pending, cancelled and `no_ci` results explicitly. A superseded cancellation is not a current failure; confirm the replacement result. Skipped/neutral is not an executed test.
3. `observed_green` means nothing current is failing, gated, pending or cancelled and at least one eligible CI item succeeded. Each explicit workflow expectation needs an exact-name successful latest run for at least one eligible workflow/event on this head (`pull_request`/`push`/`merge_group`); an older success cannot satisfy a newer skipped run of the same workflow/event. Unmet expectations yield `insufficient_coverage` unless an observed blocker takes precedence; inspect `workflowCoverage` with either verdict. This does not discover branch-protection requirements or prove job/suite execution. Inspect task-required job/suite outcomes before claiming readiness or removing temporary CI triggers; record explicit owner acceptance for any allowed red result. Unrelated workflows, older-head runs and local tests do not establish current task CI coverage. Keep local verification, CI readiness, review readiness and merge/deployment conditions separate.
4. Evidence collection grants no authority to approve workflows, rerun jobs, change permissions or retrigger CI. Unchanged known blockers do not need repeated alerts.

### CI Coverage Changes

When a change narrows or moves CI coverage, compare the effective jobs and build inputs before and after **for each affected event**. Record the axes that matter (target/architecture/libc, preset, build mode, suite or feature flags), including inputs rewritten inside a step rather than declared in a workflow matrix. A green check name, aggregate artifact count, or different job compiling the same CPU architecture does not establish equivalent coverage. Use the run's job/step logs or artifact inventory to confirm the cells actually exercised; label source-derived coverage and dry runs separately.

In the review handoff, split the cells into exercised on this head, covered by another job with stated differences, deferred to a later event (e.g. post-merge push), and unverified. Report which missing pre-merge cells need a maintainer decision instead of treating later coverage as a pre-merge pass. If a separate consumer check passes, state which outputs it consumes and what it leaves unchecked.

For CI timing claims, compare the same timing boundary on both sides: queue wait, job start-to-finish, build step, or workflow elapsed time. Retain the current head/run/attempt/job and identify the baseline by its run IDs or UTC window, inclusion rule, and sample count. Report one run as one observation; for a cohort report the median and spread. Verify event, runner/toolchain, cache state, and effective target/preset counts where available, and flag missing metadata. If the change builds fewer targets or the baseline is a different event, describe the observed latency and changed workload separately; do not report the ratio as a same-work speedup or a saving for the entire workflow. A like-for-like speed claim needs a matched rerun or comparable runs at the same scope; this guidance does not authorize reruns.

### CI Dependency Migration Verification

After an installer or fetch-path migration, make a list of workflow callers and separate changed paths from unchanged ones (including composite and third-party actions). For scheduled callers, record the cron from the pinned workflow as a nominal window, not a run timestamp; confirm the first eligible scheduled run's event, checked-out revision containing the change, run ID and attempt. A nearby alert, dispatch, retry of a prior revision, or green result from another caller does not verify scheduled adoption.

For each expected job or matrix cell, record whether the new setup step executed and completed, the tool version reported by the step when available, and whether the downstream test actually ran and passed. Mark skipped, missing and uncollected cells separately. A passed install proves that path worked on that attempt, not that the previous intermittent failure is gone or that a separate installer recovered. Use a defined observation window and per-path denominator before claiming improved reliability. This is read-only verification; it grants no authority to dispatch, rerun or widen a fix.

### Inherited CI Failures

Before calling a current-head failure inherited, identify the exact tested checkout and comparison baseline (prefer the actual base revision with equivalent CI inputs). Record both revisions, run IDs and attempts. Compare the same workflow, matrix cell and failing step, then match the failing test or first material error in the raw output. Matching red counts or job names alone are not enough. If only a previous PR is available, check that its merge is in the current base's history and label matching symptoms as prior-PR evidence, not an exact-base reproduction.

Separate matched failures, new or changed failures, and jobs with missing evidence. If `gh run view --job ... --log` returns empty despite a failed job record, try the read-only `gh api repos/<owner>/<repo>/actions/jobs/<job-id>/logs` endpoint before marking the log unavailable. Use bounded excerpts around the actual failure summary; error text from passing tests is not a failure signature. Report task-specific checks that actually ran separately, even in a red suite. Do not treat inherited red as green or as permission to merge, rerun CI or relax a gate.

### CI Run Discovery Evidence

Before concluding that an upstream run is missing or unsuccessful from a downloader/CI lookup error, inspect the failing caller at its recorded revision and retain its actual repository, workflow, event, branch, revision constraints and UTC `created_at` window. A status-filtered list returning no match is not proof of absence. Cross-check with bounded discovery without a server-side status/conclusion filter, validate the returned selectors locally, and directly GET any known or discovered matching run ID. Retain the query, observation time, run ID, head SHA, `run_attempt`, status and conclusion. Do not silently substitute another workflow, revision or creation day for the requested artifact source.

Contradictory filtered/unfiltered/direct results establish a run-discovery discrepancy, not an upstream test failure or a proven internal GitHub cause. A direct run record proves that run's presence/state, not complete discovery, artifact availability or downloader success; verify the requested artifact's run association separately when needed. A capped scan, unresolved pagination, API error or selector mismatch leaves evidence incomplete, not proof no eligible run exists. Keep lookup failures distinct from downstream test/collection failures. These checks grant no authority to rerun CI, change the downloader or credentials, or bypass existing owner gates.

### CI Failure Output Evidence

For a cancelled workflow, do not infer a job timeout, a human cancellation, or a superseding run from the run conclusion alone. Pin the run and attempt, check job conclusions and annotations for affirmative timeout evidence, and require a cancellation record or verified replacement before labeling a cancellation manual or superseded. Tag failed or incomplete evidence collection as unclassified, not as benign; retry within the authorized read scope. When changing a detector, replay a confirmed timeout, a benign cancellation, and a failed lookup separately. Keep the termination reason distinct from the first material error that preceded it; a timeout annotation does not explain why the job stopped making progress.

For a fork-transition job gated on an external observer, report three outcomes separately: protocol progress from the nodes, observer decoding and assertions, and the final job conclusion. Bind each to the same run attempt and post-fork window, and record the actual client and observer image or build revisions (not just mutable tags). Corroborate an observer decode failure with the affected object/fork and independent node-side head or finality evidence; finality does not replace the assertions that stopped running. A producer/decoder replay can verify wire compatibility, but call the CI path recovered only when the intended observer build actually runs and the required checks complete after the fork. If either stream is missing, leave its outcome unassessed.

For a test job that times out after reporting failures, inspect the saved log locally with bounded output: report oversized-line counts and lengths, then retain only short excerpts around the first failure and the last timestamps. Do not copy entire serialized states, giant diff lines or raw logs into a handoff. Record the run/job/attempt and separate the failing assertion, time spent after it and later steps that never ran. A large diff is not by itself proof of where the time was spent (test formatter, runner or log transport).

When an authorized fix changes diagnostics for large byte arrays, preserve the original comparison semantics. Check equal input, a same-length mismatch and a length-only mismatch (one input is a prefix). On failure, verify the message stays bounded as input size grows and reports both lengths plus the first differing offset or end-of-input, with at most a short context window. A faster failure is still a failure; verify later suites separately rather than counting them as executed.

### Known-Issue Filters

Before proposing a known-issue filter that downgrades a CI or interop failure, pin the workflow/harness revision, run/attempt and matrix cell, and state what positively identifies the known issue. Replay the original artifact, then change one discriminator at a time: an unrelated error, missing or conflicting context, and reversed event order where timing is part of the explanation. If end-of-run and abort paths collect different evidence, exercise both. Label edited-log controls as synthetic, not incidents. If the causal predicate cannot be established from the available evidence, leave the failure unclassified.

Assert both the per-failure classifications and the overall gate outcome: a correct match must not hide another failing assertion, and an overall red exit does not prove that the filter labeled each failure correctly. Record unmatched errors and unexecuted checks separately; a known-issue label is not a pass. This does not authorize applying a filter, changing a required check or rerunning CI.

## Code Style

- **Formatter:** Biome (not Prettier/ESLint)
- **Import order:** Sorted alphabetically by package name (biome enforces this)
- **No default exports** — always use named exports
- **Error types:** Use `LodestarError<T>` with typed error codes (enum + union type)
- **Worker/RPC errors:** Before recommending structured error codes, trace the actual serializer and consuming caller. Fields dropped in transit cannot provide caller-side code handling or observability. Keep serialization changes outside the task unless explicitly in scope.
- **Logging:** `this.logger.debug/verbose/info/warn/error` — structured with metadata objects
- **Metrics:** Prometheus-style via `this.metrics?.someMetric.inc({label: value})`

## Git Conventions

- **Commit messages:** Conventional commits — `fix:`, `feat:`, `chore:`, `refactor:`, `test:`
- **Sign commits:** `git commit -S -m "..."`
- **AI disclosure:** Add `🤖 Generated with AI assistance` to commit messages
- **Push to fork:** `git push fork <branch-name>`
- **PR target:** Usually `unstable` (or specific feature branch if noted)

## SSZ Types Pattern

```typescript
// Types defined in packages/types/src/<fork>/
export const MyType = new ContainerType({
  field1: UintNumberType,
  field2: RootType,
}, {typeName: "MyType"});
```

## Network Protocol Pattern

- Gossip topics: `packages/beacon-node/src/network/gossip/`
- Req/resp: `packages/beacon-node/src/network/reqresp/`
- Handlers: `packages/beacon-node/src/network/processor/gossipHandlers.ts`

## Key Patterns

- **Fork-aware code:** Use `isForkPostDeneb()`, `isForkPostFulu()` etc.
- **Config access:** `config.getForkName(slot)`, `config.getForkTypes(slot)`
- **Async patterns:** Prefer `async/await`, use `wrapError()` for error-or-result patterns
- **State access:** Via `chain.getHeadState()`, never hold references to old states

## ⚠️ Pre-Push Checklist (MANDATORY)

Before EVERY commit and push, run these in order:
1. `pnpm lint` — fast, catches formatting/import issues. **Must pass. No exceptions.**
2. `pnpm check-types` — catches type errors
3. Build if you changed exports: `pnpm build`

If lint fails, fix it before committing. `pnpm lint --write` auto-fixes most issues.

## Important: What NOT to do

- Don't modify files outside your worktree
- Don't run `pnpm install` unless told to (already done in worktree setup)
- Don't reformat files you didn't change (biome might want to, resist)
- Don't add dependencies without explicit approval
- **Don't commit or push without passing `pnpm lint`** — this is a hard rule from Nico
