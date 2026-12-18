Reviewer: review-wisdom
Reviewed commit: 7f60aa807d1535d620417d974b8d9b436bbe0b1d

No blocking findings. The archive-first fast path and shared slot guard are readable.

Optional regression coverage: packages/beacon-node/test/unit/chain/getCanonicalBlockAtSlot.test.ts:35. The archive mock returns a constant lookup result for each slot. Exercise a finalized slot that misses the archive, misses the hot DB because migration completed, then hits the archive. Use mockResolvedValueOnce(null) before a configured archive hit. This protects the seemingly redundant final archive read against accidental removal.
