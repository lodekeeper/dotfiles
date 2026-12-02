# Daily autonomy audit — 2026-12-02

## Practical improvement

Repaired the existing PR CI monitor's workflow-approval blind spot. The previous monitor read commit check runs only. A fresh read-only check of [Lodestar #10875](https://github.com/ChainSafe/lodestar/pull/10875), head `f3340697f7371b24fa2878c68825d993064d0f5f`, at 03:59:37 UTC found six `action_required` workflow runs but only one check run, which succeeded. These workflows were invisible to the old bad-check detector.

`scripts/github/monitor_open_pr_ci.py` now shares bounded workflow pagination and current-run selection with the existing CI-evidence helper. It excludes other-head/other-PR runs, keeps an older gate when a newer run is merely skipped/neutral, and deduplicates unchanged gates by workflow/event plus run/attempt evidence. A final head recheck prevents collection against a moving head from alerting or clearing known state. Failed/incomplete collection retains prior entries subject to the existing unchecked-state TTL. Workflow keys cannot collide with legacy check names, including names containing separators.

The existing entry point changes without a new cron or polling-cadence change. Normal collection adds a workflow-list request and a PR-head recheck per PR, plus bounded pagination when needed. Scheduled execution and message delivery were not exercised.

## Verification

| Check | Observed result |
| --- | --- |
| Actual saved #10875 API payload replay | Before: `NO_REPLY`, no recorded gates. After: six gate alerts |
| Focused monitor tests | 13 pass; dedup, run/attempt changes, supersession, collision, head changes, pagination and incomplete collection |
| Shared CI-evidence helper tests | 38 pass; combined total 51 |
| Existing GitHub guard-coverage check | Pass |
| Read-only spec-source cache check | Ready at clean `36888ee87`, tests-history age 5/14 days; generated fixtures unverified |

Replay patched collection/state functions only in memory; no live monitor invocation, production alert-state mutation or network request occurred during replay/tests. The live evidence collection itself used read-only GitHub GETs and an isolated access-guard cache; acting login was `lodekeeper`. Independent design review preceded coding. Code review found an exact-key collision; the corrected namespace and regression were independently approved, with all 51 tests rerun successfully.

Private before-snapshots, raw API evidence, replay output and verification logs are under `memory/autonomy-audit/2026-12-02/`.

## Remaining blockers and next work

| Workflow | Concrete remaining requirement | Next authorized work |
| --- | --- | --- |
| PR review | Opening a PR does not complete ownership; every current bot/human finding needs reconciliation | Review all current findings and owner requirements against the tested head; record the actual outcome or owner blocker. This patch does not collect bot reviews. |
| CI fix | Workflow gates still need an authorized maintainer; legacy check collection is first-page-only and does not reconcile superseded bad checks | Obtain approved workflow/rerun action, then inspect required current-head job/suite outcomes. Silence is not CI green. |
| Spec implementation | Generation-time provenance, installed-fixture mapping and executed path coverage | Pin the task revision and collect these records during actual generation/testing. Source readiness is prerequisite evidence only. |
| Devnet debugging | Actual fresh target/query execution, independently expected log sources and verified receipt | Discover current endpoints/labels, use existing schema/coverage helpers and distinguish collection health from node health. Saved 00:18 monitoring is attributed, not re-probed. |

No bot-review automation, GitHub mutation, workflow approval/rerun, production monitor-state update, product patch/test, source refresh, fixture generation, fleet operation, skill publication, installation, Gateway/config/scheduler change, restart, commit/push or external post. Existing owner-gated work remains parked. Scheduler owns final delivery.
