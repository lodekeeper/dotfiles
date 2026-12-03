**Motivation**

`SeenPayloadEnvelopeInput` evicts by insertion order once it holds more than its max size entries. Entries are also seeded for gossip blocks retained for unknown parent sync and for blocks downloaded by root, of which only the proposer signature is verified. These can evict entries of validated or imported blocks that are still needed.

**Description**

- `add()` takes an optional `{unvalidated: true}`, set by the unknown parent branch of the gossip block handler and by `downloadByRoot`
- `pruneToMaxSize()` evicts unvalidated entries whose block is not in fork choice yet first, then falls back to insertion order as before
- once such a block passes gossip validation or is imported it is treated like any other entry. Adding an existing entry without `unvalidated` promotes it in place, and a later unvalidated add does not downgrade it
- the `REPEAT_PROPOSAL` import path passes `{unvalidated: false}` explicitly
- these evictions use the `capUnvalidated` prune reason, `cap` stays for the insertion order fallback

If an unvalidated entry is evicted, `getOrReload()` rebuilds it after import as before.

**Testing**

Unit tests for the cache, the gossip handler (both unknown parent error codes) and `downloadByRoot`. The 5 new tests fail on unstable and pass with this change. Promotion and no-downgrade are covered in both arrival orders, and each of those cases fails when its fix is reverted, as does the `REPEAT_PROPOSAL` priority assertion.

> This PR was written with AI assistance.


