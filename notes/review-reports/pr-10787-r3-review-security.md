Reviewer: review-security
Reviewed commit: d8bcfd301bf15004046fe8f507fbf5fabecc39ef

No findings in the API response contract review. For strict finalized Gloas ancestors, the guard requires a canonical EMPTY variant with the same root. It returns 404 before fetching columns or an envelope. A pruned node does not satisfy the guard. The checkpoint payload remains unfinalized; its optimistic status depends on the FULL node, not beacon block finality. Pre-Gloas metadata is unchanged. Static diff review only.
