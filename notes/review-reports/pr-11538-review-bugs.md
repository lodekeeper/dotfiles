# Review Findings — review-bugs — 11538

Reviewer: review-bugs
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee
Generated at: 2026-12-30 04:51 UTC

## A lagging pre-Gloas prune leaves an orphaned payload envelope in the hot database

**File and line** `packages/fork-choice/src/forkChoice/nativeForkChoice.ts:1211`  
**Severity** should-fix

**Bug**

A branch that diverged before the last pre-Gloas checkpoint can already have a Gloas block with a FULL payload when that checkpoint finalizes. The archive job deletes the orphaned block but skips envelope deletion because its checkpoint predates Gloas. If finality advances into Gloas before this job prunes, the new call removes the orphan’s root from fork choice. The next job can no longer list it for cleanup.

**Impact**

The orphan’s full envelope remains in hot storage after both jobs finish. Later archive sweeps no longer have its root.

**Evidence**

I reproduced this with synthetic checkpoints on the mainnet preset, the native fork choice, the ArchiveStore queue and an isolated BeaconDb. With Gloas at epoch 10 and epoch 8 finalized, I persisted a slot 321 envelope on a branch outside the epoch 9 checkpoint. I paused the epoch 9 job after its block sweep, finalized epoch 10, then resumed the queue.

| After both jobs | Orphaned block in hot DB | Envelope in hot DB |
| --- | --- | --- |
| PR head | Absent | Present |
| Same run with the previous lag guard restored | Absent | Absent |

**Fix**

Before pruning, delete hot envelopes for orphaned FULL variants based on each orphan’s own fork. This lets a pre-Gloas job clean up Gloas orphans while preserving the new pruning behavior for lagging jobs.
