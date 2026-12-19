Reviewer: review-bugs
Reviewed commit: c40284b755 (plus local diff)

Approved — no functional blockers. V4 returns HTTP 400 when the requested slot is equal to or earlier than the selected proposer parent’s slot, before builder requests or state regeneration. The guard does not compare against wall-clock time, so a request after its parent remains eligible even if the clock has advanced. V3 is unchanged.

The new cases cover equality and an earlier request and assert regeneration is skipped. Existing success cases cover parent + 1. Static review only; tests not run as requested.
