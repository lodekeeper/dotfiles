Reviewer: review-security
Reviewed commit: c40284b755 (plus local diff)

**Approve — no blockers.** V4 returns 400 when the requested slot is at or before the selected proposer parent, not based on wall-clock age. The check precedes builder requests and state regeneration. The new cases hold the clock fixed, vary the parent across both invalid boundaries, and verify 400 with no regeneration. Existing success cases cover the immediately preceding parent.

Read-only review of the two changed files; tests not run as requested.
