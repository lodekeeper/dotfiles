# #10898 promotion design consult

Reviewed base: `f38d2fa556c7fd2e56bb48271d3a99c6b91ab41c`, `/tmp/lodestar-payload-cap-reason`.
Reviewed dirty diff: four files, 43 insertions/6 deletions: seenPayloadEnvelopeInput.ts, gossipHandlers.ts and their two unit-test files. Read-only source review; no tests run or source edited.

## Verdict

No correctness-critical source correction found. The existing-entry deletion is the minimal monotonic-priority change: default/false promotes, true never downgrades; it leaves map insertion order, object identity, and staged payload/columns unchanged. No pruning call is needed on promotion because no insertion occurred and the cap already holds.

Actual caller check: successful gossip passes the helper's default undefined opts; unknown-parent gossip and downloadByRoot explicitly pass true; range sync and API admission use default opts. Consequently the latter normal admissions also promote existing entries, consistent with the existing default-priority contract. REPEAT_PROPOSAL now explicitly passes false behind the existing signature-verified retained-root, known-parent and Gloas known-parent-payload guards, followed immediately by full import. Existing bounded alternate admission remains unchanged.

`pruneToMaxSize` scans unvalidated roots first, drops their flag when fork choice already knows them, then evicts ordinary inputs by original insertion order. Removing a promoted root from the side set is sufficient, with no remove/reinsert or object reconstruction. Ordinary priority is not a permanent survival guarantee once there are no unvalidated candidates.

## Concrete test corrections

- Add default-opts cases (undefined) in both arrival orders, retaining explicit-false cases: recovered cases currently exercise only explicit false, while successful gossip supplies undefined.
- Keep negative controls scoped separately: removing promotion must fail the promotion case; re-adding the true flag on an existing ordinary entry must fail no-downgrade; deleting/changing repeat's explicit false must fail its exact mock-opts assertion.
- Object-identity assertion already proves reuse rather than recreation. If a staged-envelope assertion is added, attach it before promotion and assert it remains on the same input; do not broaden into payload-import tests.

No cache redesign or live A/B work required by these findings.
