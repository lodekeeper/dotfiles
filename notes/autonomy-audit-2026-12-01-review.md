# Daily autonomy audit — 2026-12-01

## Practical improvement

Corrected GitHub access-reason handling in Step 0b of `scripts/ci/CRON_PROMPT.md`. The existing guard returns exit 2 for both quota limits and suspension/inaccessibility, but the runbook called every exit-2 result suspension. Saved 2026-11-30 notes record quota exhaustion at 5000/5000 and a misleading `gh auth status` “token invalid” result, followed by recovery after reset.

The runbook now distinguishes the guard's rate-limit prefix (`GITHUB_RATE_LIMITED_SKIP`) from its suspension prefix (legacy `GITHUB_SUSPENDED_SKIP`), leaves unfamiliar exit-2 reasons inaccessible/unknown and stops detector/GitHub work in every blocked case. It retains scheduled retry ownership and warns against credential replacement based only on that auth message.

This is documentation-level classification guidance, not enforced end-to-end reason propagation. Detector/helper fail-safes still emit the legacy suspension marker for every exit 2; the guard itself also groups generic 403/blocked responses with suspension. Those are explicit remaining limitations, not repaired by this change. Neither cached cases nor a passing coverage check establish current GitHub access or independently prove account suspension.

## Verification

| Check | Observed result |
| --- | --- |
| Isolated cached rate-limit state | Exit 2; distinct rate-limit prefix; no `gh` invocation |
| Isolated cached suspended state | Exit 2; distinct suspension prefix; no `gh` invocation |
| Existing GitHub guard-coverage check | Pass; required guard path and legacy marker retained |
| Read-only spec-source cache check | Ready at clean 36888ee87, tests-history age 4/14 days; generated fixtures unverified |

Offline cases used separate private state files and a fake `gh` sentinel, not the shared production access cache. Exact commands/results are retained in `memory/autonomy-audit/2026-12-01/cached-guard-verification.json`. The focused checks verify existing cached guard behavior and static coverage, not live API failures, runbook execution or a CI fix. Independent design review preceded the edit.

## Four-workflow assessment

| Workflow | Concrete remaining requirement | Next authorized work |
| --- | --- | --- |
| PR review | Exact-head behavior/CI evidence, every finding reconciled, authorized delivery | Keep access failure reasons distinct; reconcile current owner requirements and findings against the tested head. No live review here. |
| CI fix | Access-reason propagation beyond the prompt; raw-job evidence, duplicate check and comparable trigger/baseline | Retain guard evidence and required current-head job outcomes. Scope a structured downstream reason change separately if needed; no claim it is fixed now. |
| Spec implementation | Generation-time provenance, installed-fixture mapping and actual executed coverage | Pin the task revision and collect those records during real implementation; verify containing release-tag ancestry where required. Source readiness alone is insufficient. |
| Devnet debugging | Fresh target/query execution, independently expected log sources and verified delivery | Discover fresh labels/endpoints, use existing schema/coverage helpers and separate collection health from node health. Saved 02:18 monitor results are attributed, not re-probed. |

The notification-sweep quota fix was already implemented before this audit; no second cache fix, new polling job or live sweep was needed. Existing owner-gated configuration and fleet-delivery work was not resumed.

No install, credentials, Gateway/config/scheduler change, restart, product patch/test, source refresh, fixture generation, CI rerun, detector/tracker mutation, fleet operation, commit/push or external post. Scheduler owns final delivery.
