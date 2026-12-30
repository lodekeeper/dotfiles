# Review Findings — review-wisdom — 11538

Reviewer: review-wisdom
Reviewed commit: 3c73129c1ea6a7b8228ffd67a1d3a8afd6e9d6ee
Generated at: 2026-12-30 04:48 UTC

Scope: clean-code / convention review of the 10 changed files. Read `Store.prune` in full (checkpoint lookups, ancestry guard, `anchor_ancestor_count`, `root_base_status`, head cache and vote remaps), `NativeForkChoice.prune` and the native error mappers in the same file, `ArchiveStore.processFinalizedCheckpoint`, and `archiveBlocks`.

Overall the change is small and well-shaped. The removed TS guard and its comment are gone cleanly, the new Zig guard sits with the other guard clauses ahead of any mutation, and the new Zig and TS tests read as scenarios (lagging prune, then catch-up). The findings below are about keeping the new rejection path consistent with how the rest of the store and its TS wrapper expose errors.

## Findings

### 1. `NotFinalized` leaks through the TS boundary as an untyped native error (should-fix)

- **File:Line:** `packages/fork-choice/src/forkChoice/nativeForkChoice.ts:1211`, asserted at `packages/beacon-node/test/unit/chain/forkChoice/nativeUnfinalizedAnchor.test.ts:95`
- **Principle:** Lodestar convention: error codes via the `LodestarError` type system, not string matching. Consistent patterns.
- **Current:** `prune` has two rejection paths now. An unknown root becomes `ProtoArrayError({code: FINALIZED_NODE_UNKNOWN, root})` at line 1204. A known root off the finalized chain comes out of `this.store.prune(...)` as a plain native `Error` whose `code` is the Zig name `"NotFinalized"`. The beacon-node test matches it by message: `toThrow("NotFinalized")`. The same file already converts Zig error names into typed errors (`toInvalidBlockError`, `toInvalidAttestationError`, `toPayloadDeliveryError`, all keyed on `nativeErrorCode(e)`).
- **Suggested:** Map it where the call is made, the same way the other mappers do:
  ```ts
  let remap: Uint32Array | undefined;
  try {
    remap = this.store.prune(fromHex(finalizedRoot));
  } catch (e) {
    if (nativeErrorCode(e) === "NotFinalized") {
      throw new ProtoArrayError({
        code: ProtoArrayErrorCode.FINALIZED_NODE_NOT_ANCESTOR, // new code, or the closest existing one
        root: finalizedRoot,
        finalizedRoot: this.fcStore.finalizedCheckpoint.rootHex,
      });
    }
    throw e;
  }
  ```
  Then assert on the typed error in the test with the existing helper `expectThrowsLodestarError` (`packages/beacon-node/test/utils/errors.ts`), as `verifyBlocksSanityChecks.test.ts` and `batch.test.ts` do.
- **Why:** `processFinalizedCheckpoint` catches everything and logs `"Error processing finalized checkpoint", {epoch}, e`. A typed error carries both roots into that structured log, where a bare `NotFinalized` says nothing about which root was rejected or what finality was at the time. It also keeps `prune` itself consistent (both of its rejections typed) and lets tests depend on a stable code rather than a Zig identifier. Precedent the other way exists (`ValidatorIndexOutOfRange` is asserted as a raw string in `nativeOnAttestation.test.ts`), so if the intent is to treat this as a caller bug that should never fire, a short note to that effect would also settle it; but then the beacon-node test is effectively pinning a native identifier as public behaviour.

### 2. Make `NotFinalized` part of the store's documented error contract (suggestion)

- **File:Line:** `src/fork_choice/store.zig:1862` (error), `src/fork_choice/store.zig:92-127` (`pub const Error`), `src/fork_choice/store.zig:1855-1858` (doc comment), `bindings/src/fork-choice.d.ts:227-232`
- **Principle:** Explicit over implicit; the contract lives next to the API.
- **Current:** `Store.Error` (re-exported as `fork_choice.Error`) is the list of names the TS side keys on, and it already has the sibling `NotFinalizedDescendant`. The new `NotFinalized` only exists in `prune`'s inferred error set. The Zig doc comment says "`finalized_root` is the current finalized block or an ancestor of it", which reads as a caller precondition even though the function checks it and fails. The d.ts JSDoc says the same and does not name the thrown codes, unlike neighbours such as `confirmedRoot` ("Throws when ...", line 181) and `shouldExtendPayload` (line 277).
- **Suggested:**
  - Add `NotFinalized` to `Store.Error` next to `NotFinalizedDescendant`.
  - Phrase the Zig doc as behaviour, matching `onPayloadInvalid`'s "or fails with `error.UnknownBlock`" style, e.g. "Fails with `error.UnknownBlock` for an unknown root and `error.NotFinalized` when it is neither the finalized block nor one of its ancestors."
  - Mirror that in the d.ts: "Throws `UnknownBlock` / `NotFinalized` otherwise."
- **Why:** The error vocabulary is the interface between Zig and the TS mappers. Keeping it in one declared set, and naming the codes at the boundary declaration, means the next person writing a mapper (finding 1) finds the code without reading the function body. (`AnchorUnrealizedCheckpointMismatch` and `FastConfirmationUnsupported` are already outside the set; no need to touch them here, just don't add a third.)

### 3. `IForkChoice.prune` JSDoc describes a caller scenario instead of the contract (suggestion)

- **File:Line:** `packages/fork-choice/src/forkChoice/interface.ts:306`
- **Principle:** Document enduring preconditions beside the owning API; keep lower layers free of caller detail.
- **Current:** "Prune items up to a finalized root, which is older than the finalized checkpoint while the archiver lags." The archiver is a beacon-node component, and the sentence is an observation about one caller rather than what an implementation may assume or must do. It also doesn't say the root must be on the finalized chain, which the native implementation now enforces.
- **Suggested:** State the contract and leave the motivation to the commit message, e.g.:
  ```ts
  /**
   * Removes and returns every block that does not descend from `finalizedRoot`.
   * `finalizedRoot` is the finalized checkpoint block or one of its ancestors.
   */
  ```
- **Why:** `@lodestar/fork-choice` sits below beacon-node, and its interface docs should still be accurate if the archiver changes how it batches jobs. A precondition written as a precondition is also what a second implementation (the TS proto-array, which does not check ancestry) needs to know it must uphold or reject.

### 4. Parse the JS argument before doing store work in the NAPI `prune` (suggestion)

- **File:Line:** `bindings/napi/ForkChoice.zig:525-527`
- **Principle:** Fail fast; validate JavaScript-controlled input at the NAPI boundary before allocating (AGENTS.md, Zig and native bindings).
- **Current:** `old_roots` is duplicated first, and `rootArg(finalized_root)` is evaluated afterwards, nested inside `try store.prune(try rootArg(finalized_root))`. The `defer` frees correctly, so this is about shape, not a leak.
- **Suggested:**
  ```zig
  pub fn prune(self: *ForkChoice, finalized_root: js.Uint8Array) !?js.Uint32Array {
      try self.enter();
      const root = try rootArg(finalized_root);
      const store = &self.inner.store;
      const old_count = store.blockCount();
      const old_roots = try allocator.dupe(Root, store.blocks.items(.root));
      defer allocator.free(old_roots);
      if (try store.prune(root) == 0) return null;
      ...
  ```
- **Why:** Reading top to bottom, argument decoding, then snapshot, then mutation is the order a reviewer expects at an FFI boundary. A malformed root then fails before any allocation, and the snapshot and remap code is visibly independent of the JS input.

## Not flagged

- Repeating `store.prune(store.finalized_checkpoint.root)` across the Zig tests and the spec runner is explicit and short; a helper would hide which root each test prunes to.
- Naming in `Store.prune` (`finalized` for the prune root, `latest_finalized` for the checkpoint block) is understandable with the doc comment; a rename would touch untouched lines for little gain.
