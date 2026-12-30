# Review Findings — review-bugs — 11477

Reviewer: review-bugs
Reviewed commit: 855bb38c44f5412b5999c3dcff8f8a3df0d353a0
Generated at: 2026-12-30 06:43 UTC

## 1. The new Gloas regression test fails on the minimal preset

**File and line** `bindings/test/forkChoice.test.ts:290`  
**Severity** should-fix

**Bug** The test passes `gloasConfig` directly to `BeaconConfig`. That fixture inherits `PRESET_BASE: "mainnet"` even when `LODESTAR_PRESET=minimal` selects the minimal addon. The constructor throws `PresetMismatch` at line 290.

**Impact** The minimal run fails before it checks the status read, the missing parent state, or propagation of the INVALID verdict.

**Evidence** I ran the fork-choice binding test file with Vitest against both local addons. Mainnet passed 21/21. Minimal passed 20/21, with only the new test failing at `290:20`. I applied the change below in memory and both presets passed 21/21.

**Fix** Keep the Gloas fork schedule and use the preset already selected at line 17.

```ts
const config = new bindings.BeaconConfig({...gloasConfig, PRESET_BASE: chainConfig.PRESET_BASE}, new Uint8Array(32));
```

## Production review

No functional bugs found in the changed production code. Status reads and head selection share the same per-node calculation. Pruning preserves parent order and the inherited verdict. Head-dependent reads still compute the head when needed. An additional in-memory check passed on both presets for pruning, invalidation of a retained payload, and subsequent best-child and head selection.
