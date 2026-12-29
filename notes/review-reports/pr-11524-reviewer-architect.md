# Review Findings — reviewer-architect — 11524

Reviewer: reviewer-architect
Reviewed commit: dc580f94998bb112ef4008c3b67cc2db52c75748
Generated at: 2026-12-29 11:31 UTC

## Repeated scans can make pruning quadratic

**Scope**  
Native fork choice, `src/fork_choice/store.zig:1988` (`Store.rememberPruned`)

**Severity**  
suggestion

**Issue**  
The store tracks import order with `kept_before`, a position in the live block array. Each surviving record independently searches `remap` for the next kept block, even when many records share the same position.

**Evidence**  
Before F finalizes, import F, its child G, then P blocks outside F’s subtree, then D blocks descending from F but outside G’s subtree, and finally a child of G. Pruning at F gives all P remembered roots `kept_before = 2` (lines 1994–2006). At the next prune, G has index 1, so all P records survive the check at line 1983. Each `findNone` at line 1988 starts at index 2 and skips the same D `NO_BLOCK` entries.

**Impact**  
A single prune can visit P × D dropped entries while updating import order. An in-memory model of these two prunes counted 1,024 skipped entries with P = D = 32 and 4,096 with P = D = 64. These counts describe worst-case work. Production latency was not measured.

**Recommendation**  
When remembered records need remapping, compute the number of kept blocks before each old index once, including the end position `remap.len`. Each record can then translate `kept_before` in constant time while preserving the same expiry rule.
