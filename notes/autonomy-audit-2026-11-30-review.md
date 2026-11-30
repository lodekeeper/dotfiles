# Daily autonomy audit — 2026-11-30

## Practical improvement

Added `scripts/debug/check-loki-coverage.py`, an offline, stdlib-only checker for saved Grafana/Loki metric responses. Yesterday's release investigation discovered that Docker-style job selectors missed native systemd beacon/validator streams. Empty error results cannot support a clean finding without checking expected log-source coverage.

The helper requires an independently specified stream inventory and intended start/end/step grid, checks exact collection-parameter agreement, and reports missing streams or nonpositive/missing bins. Failed/malformed/warning responses, nonfinite/negative values, duplicate identities/timestamps and off-grid samples fail closed. Exit codes: 0 covered, 1 incomplete, 2 unknown/invalid. Unmatched extra series are reported, not treated as expected streams. It performs no network access or file writes.

The module's runnable usage and manifest schema document discovery before selection, explicit inventory rather than a beacon/validator Cartesian product, and hourly lookback/evaluation alignment. The checker does not parse LogQL semantics or establish freshness, continuous collection, node health, absence of errors or completeness of later error searches. It is available for manual use; no existing collector or automation was changed to invoke it automatically.

## Verification

| Check | Observed result |
| --- | --- |
| Focused unit/CLI suite | 11 tests passed; independently rerun by reviewer |
| Saved RC1 native log-count response | 8/8 expected streams, 24/24 positive bins each |
| Saved RC2 native log-count response | 8/8 expected streams, 24/24 positive bins each |
| RC1 and RC2 Docker-only controls | Each correctly incomplete: 0/8 expected native streams covered |
| Read-only spec-source check | Ready at 36888ee87, tests-history age 3/14 days, generated fixtures unverified |

Independent design review preceded implementation. Final code review approved with no blocking findings and independently reconstructed the expected inventory/time bounds for both native fixtures. Private manifests and exact replay results are in `memory/autonomy-audit/2026-11-30/`; source responses remain in the original private release evidence directory. Synthetic tests contain no fleet inventory.

## Four-workflow assessment

| Workflow | Concrete remaining requirement | Next authorized task |
| --- | --- | --- |
| PR review | Exact-head behavior/CI evidence, all-findings reconciliation and authorized delivery | Reconcile the resulting tree with current owner requirements and relevant paths before a verdict. No live review performed here. |
| CI fix | Raw-job evidence, duplicate-work check and comparable trigger/baseline plus required job outcomes | Verify the complete fix under its actual trigger. Saved 11-29 clean detector output covers only its deduplicated scope. |
| Spec implementation | Generation-time provenance, installed-fixture mapping and executed coverage | Pin the task revision and capture those records during a real implementation. Today's cache check is prerequisites only. |
| Devnet debugging | Expected-source coverage before interpreting empty searches; fresh target/query execution during actual work | Discover actual labels and use the helper on new, unfiltered log-count evidence. Automatic adoption and native-routing skill guidance remain follow-ups. |

The existing Grafana Loki skill was read for this audit; it lacks native systemd routing guidance. Workshop inspection could not update that non-Workshop skill. No replacement/duplicate skill was created or skill published; the working method is documented in the new helper. Existing owner-gated fleet-delivery/configuration decisions were not re-probed or resumed.

No install, Gateway/config/scheduler change, restart, product patch/test, fixture generation, CI rerun, detector/tracker mutation, fleet operation, commit/push or external post. Scheduler owns final delivery.
