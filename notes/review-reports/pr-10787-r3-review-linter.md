Reviewer: review-linter
Reviewed commit: d8bcfd301bf15004046fe8f507fbf5fabecc39ef

Optional nit, packages/beacon-node/src/api/impl/beacon/blocks/utils.ts:77-82. Keep the subtle precondition and archival rationale; the first sentence repeats the predicate. Suggested shorter JSDoc:

    /**
     * Only check strict finalized ancestors; the checkpoint's own payload is still open.
     * Before archival, the hot DB can still hold the orphaned FULL envelope and columns.
     */

Otherwise consistent with local conventions. Static review only.
