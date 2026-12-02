# PR #10892 review result

Reviewed commit: 4fae458b94158b4cb5b8a9a9318aa938bb7f2384

## Verdict

Sound design, no blocking finding. Subsidy is a local pricing policy, added before min/max and collateral rejection. Expiry is inclusive and keyed to the proposal slot. Default zero preserves behavior. CLI wiring and validation are present. Four persona reports verified for exact head; draft response sanity-checked independently.

One nonblocking description correction: minValueGwei already allows bidding above payload revenue; it is a floor, not the additive premium introduced here. Cutoff stops the subsidy only, not the existing floor. No GitHub review or comments posted: user requested opinion in builder review thread.

## Verification

82/82 tests passed in all 3 changed test files: bidPolicy (54), bidder (11), CLI builder handler (17). Node 24.22.1, installed Vitest 4.0.7. Isolated detached worktree /tmp/lodestar-review-10892. Temporary vitest.review10892.config.ts aliases every workspace export to exact-head source; #bytes aliases Node source; native dependency uses existing compatible binary/JS at /tmp/lodestar-review-v2-10811/bindings. External dependencies reused without package-manager mutation. No tracked files modified.

Initial attempts found missing #bytes source alias and an old native execution-block-hash export; both local harness issues corrected before successful run. Biome 2.6.3 check crashed on donor dependency paths outside its worktree root; lint not verified. No type check claimed. CI workflows at exact head are action_required (fork approval), not passing code checks. Gloas pinned v1.7.0-beta.5 permits collateral-backed external bids above payload revenue (can_builder_cover_bid/process_execution_payload_bid).
