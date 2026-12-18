Reviewer: review-bugs
Reviewed commit: 7f60aa807d1535d620417d974b8d9b436bbe0b1d

### P2: A finalized beacon block need not have a canonical payload
**File:Line:** packages/beacon-node/src/chain/chain.ts:920

**Bug:** For a pre-checkpoint Gloas slot with an EMPTY canonical ancestor and a retained FULL envelope, the new fallback returns the finalized block before migration. The envelope route now reaches its finalized path and skips the FULL check. Both serialized and decoded getters consult the cache and hot DB before the archive. They return the orphan FULL marked finalized until cleanup. On the parent, the same by-slot request misses the block archive and returns 404.

**Evidence:** The ancestor walk distinguishes EMPTY/FULL, but the per-slot summaries return default PENDING. The envelope handler uses the checkpoint-root distinction only; this does not establish that the finalized chain included the payload. Hot data exists independently: archive processing migrates canonical blocks before deleting non-canonical payloads. Static code review, not a live repro.

**Fix:** Keep returning the beacon block; guard the payload endpoints against a finalized ancestor with a canonical EMPTY variant while it is still retained in fork choice. Preserve latest checkpoint behavior. Add a by-slot regression with the FULL envelope present in hot storage and an EMPTY canonical parent variant.
