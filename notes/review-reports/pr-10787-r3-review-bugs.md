Reviewer: review-bugs
Reviewed commit: d8bcfd301bf15004046fe8f507fbf5fabecc39ef

No functional regressions found in the four-file delta from da9632de74. The guard checks for a matching canonical EMPTY ancestor before reading columns. A FULL ancestor, the checkpoint's still-open payload, and a pruned slot without a canonical node do not trigger it.

The supplied numeric-slot logs show 128 columns and one blob incorrectly marked finalized before the fix and 404 for both afterward. The envelope returned 404 on both revisions. The separate FULL control passed. This was a review of code and existing test logs, not a live network run.
