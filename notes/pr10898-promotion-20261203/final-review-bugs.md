# Final Bug Hunter / small-diff clean-code review

Reviewed base: `f38d2fa556c7fd2e56bb48271d3a99c6b91ab41c`.
Reviewed patch: `follow-up.patch`, SHA256 `0406aa5774712e6c1fff6480dfacd671dc46085e962ad567f64b6309016497e5`.
Scope: exactly the four files in `changed-files.txt`; source read-only, no test execution or external writes. Runtime and mutation checks belong to parent.

## Findings

No findings.

## Source-inferred regression sensitivity

The four arrival-order cases preserve identity and test priority through observable eviction rather than private-set inspection. With promotion removed, each true-first case leaves the target first in unvalidated insertion order; the MAXth new entry forces eviction of the target instead of the first filler, failing target-survival and filler-eviction assertions. With an existing ordinary entry downgraded by a subsequent true add, the undefined-first and false-first cases likewise mark the target before fillers and fail those assertions. The default hasBlockHex mock returns undefined, so the import-promotion bypass cannot mask either mutation.

The repeat-proposal assertion captures the same cache mock used by the helper and requires exactly one call with explicit `{unvalidated: false}`. Removing that argument or changing it to true fails the assertion. This establishes explicit call-contract coverage, not runtime cache integration or full-import correctness.

The existing-entry mutation deletes only priority metadata, preserving the original object and insertion order. It does not create size growth, so an extra pruning call is unnecessary. The small diff adds no abstraction, mutable duplicate state or unrelated code.
