Reviewer: review-devils-advocate
Reviewed commit: 7f60aa807d1535d620417d974b8d9b436bbe0b1d

## Devil's Advocate Review

### Overall Assessment
Archive-first plus a canonical hot fallback is the right approach for by-slot block availability. A finalized checkpoint can be observable before migration, and by-root lookup alone cannot return earlier ancestors.

### Objection
**packages/beacon-node/src/chain/chain.ts:920:** Deferring every payload distinction to the existing checkpoint-root rule loses the pre-checkpoint EMPTY case while an orphan FULL remains in hot storage. Preserve the by-slot block fix, but distinguish whether that payload was included before serving it. Do not blanket-reject the checkpoint's own payload. This is the same issue as the bug review, not a separate finding.

### Verdict
RECONSIDER the dropped payload guard, not the archive-first strategy.
