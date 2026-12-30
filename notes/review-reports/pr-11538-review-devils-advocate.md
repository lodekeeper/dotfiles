# Review Findings — review-devils-advocate — 11538

Reviewer: review-devils-advocate
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee
Generated at: 2026-12-30 04:48 UTC

## Devil's Advocate Review

Reviewer: review-devils-advocate
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee

### Overall Assessment
The approach is sound. Pruning to the root the archive job has just swept is the smallest correct fix. It brings native in line with the TS fork choice, and I found no simpler path that is also correct.

### Objections
No findings.

### Why each challenge was dropped

**Necessity: the problem is real.**
- With the old guard (`finalizedRoot !== fcStore.finalizedCheckpoint.rootHex` returns `[]`), native prunes only when a job's root still equals the current finalized root at prune time.
- During range sync, the job queue (up to 256 entries) lags finality. Finality can also move during the job's own awaits (archiveBlocks, pruneHistory, state archive). So under sustained lag, prune never runs until sync finishes.
- The cost is more than memory. Native `getAllAncestorAndNonAncestorBlocks` scans every block in the store. Each lagging job also re-walks and re-migrates the whole range back to the last pruned root. Per the #11041 analysis (gist D1/P1), DB reads grow quadratically with the lag, and the late-block metric double counts when synced.
- #11041 filed P1 under "Document", but the gist's own action already said "consider letting ST prune take a target root". Fixing it in a few lines beats documenting unbounded growth.

**Simpler alternatives: none that are correct.**
- *Coalesce the archive queue so jobs always use the latest finalized root.* This does not remove the race: finality can still move between the `archiveBlocks` listing and `forkChoice.prune` (archiveStore.ts), so the guard would still skip. It also changes per-checkpoint state archiving semantics.
- *Prune first and let archiveBlocks consume the returned `ProtoBlock[]` (snapshot-at-finalization, like Teku's store transaction).* Bigger change across files not in this PR. It also loses the current crash-safe ordering: if archiving fails after the prune, those blocks are gone from fork choice and never get migrated or deleted.
- *Keep the guard but prune to the current root.* This is the exact hazard the original author named in the #10564 review ("that walk would miss the non-canonical blocks between the two roots"). Pruning to the job's own root avoids it.
- *Keep a no-arg Zig `prune()` and add `pruneTo(root)`.* This would only save the mechanical test call-site churn (~12 lines). One code path with an explicit root is cleaner.

**Root cause vs symptom: this fixes the root cause.**
The root cause was the Zig API: `Store.prune` could only target `finalized_checkpoint.root`. The PR changes that API (src/fork_choice/store.zig:1859). The removed TS guard was only a workaround for it.

**Consistency with the archiver:**
- Native prune to root `r` drops exactly `ancestors(r) \ {r}` plus the non-descendants of `r`. That is the same set the job's `getAllAncestorAndNonAncestorBlocksDefaultStatus(r)` listed, since native non-ancestors cover every non-descendant, including those imported later.
- Blocks imported between listing and prune descend from the current finalized block, which descends from `r`, so none are dropped unlisted.
- The P3 fix (#11174, `blockIndex >= 0` in nativeForkChoice.ts) still lists the store root's off-path EMPTY/FULL variants. Pruning more often does not reintroduce the envelope leak that gist D3 noted only appeared after a real prune.
- The new nativeNonAncestors test covers the "lagging prune, then later job still lists the orphan" sequence.

**Spec interpretation:**
Not applicable. Spec `Store` never prunes (gist: SPEC-SILENT). Pruning to an ancestor of the finalized block keeps a superset of what pruning to the finalized block keeps, so it is safe against any spec rule that depends on finalized descendants.

**Cross-client precedent: it matches.**
The TS `ProtoArray.maybePrune(finalizedRoot)` already takes an arbitrary finalized root with no "must equal current" guard, and the PR copies that contract. Lighthouse and Teku avoid the issue differently: their DB migration does not read pre-finalized blocks out of fork choice. Copying that would mean decoupling archiveBlocks from fork choice, which is a much larger redesign and out of scope.

**Hidden costs: small.**
- No new state fields and no per-fork branching.
- One new error path (`NotFinalized`), reached only through caller misuse. Job roots are past or current finalized roots, which are ancestors of, or equal to, the current finalized block. It fails fast at the owning API, as AGENTS.md asks.
- The added `isAncestor` check is a single `getAncestor` walk, much cheaper than the O(n) compaction that follows.
- Prune now runs once per lagging job, at O(n) in Zig plus the TS map rebuild. But each job's archiveBlocks walk is already O(n), and a bounded n makes head computation cheaper on every imported block. Net cost goes down.

### Non-blocking note
After merge, mark #11041 P1 as fixed (it currently sits under "Document"). The gist's D1 consequences (re-walks, double-counted late-block metric) are resolved by the same change and can be closed with it.

### Verdict
SOUND. No fundamental issues.
