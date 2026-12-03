Verified `8aa5acd`: the builder files match `147d5089dd`, including the boolean poll mock, so the merge-conflict blocker is cleared. Thanks for applying it; this supersedes my earlier fast-forward instructions.

Both nits are non-blocking. Detaching the retry would keep subsequent slot callbacks and pruning from waiting on HTTP; I would retain the in-flight guard and handle rejection at the detached call site (the clock currently catches awaited callback failures). No current `mockPendingPayments` caller supplies the third position item, so it can be removed.
