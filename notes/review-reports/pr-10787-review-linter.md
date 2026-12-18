Reviewer: review-linter
Reviewed commit: 7f60aa807d1535d620417d974b8d9b436bbe0b1d

Nonblocking comment nits (AGENTS.md, Comments):

- packages/beacon-node/src/chain/chain.ts:913-915: the moved three-line comment narrates the cache lookup and hot fallback. Keep only the reason, e.g. `// The block may still be awaiting DA reconstruction in the input cache`.
- packages/beacon-node/src/chain/chain.ts:923-925: shorten the moved fallback explanation to the race invariant, e.g. `// The archiver may have moved the block since the first archive read`. This preserves the rationale for reading twice without the speculative lock TODO.

Other comment additions capture protocol or ordering details. No blocking style findings.
