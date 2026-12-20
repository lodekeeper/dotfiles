Reviewer: review-defender
Reviewed commit: d8bcfd301bf15004046fe8f507fbf5fabecc39ef

No findings in the four-file follow-up. The new cases reuse the existing in-memory API fixtures and mock both root and slot block resolution. For EMPTY, both lookups return 404 without a column read. The FULL control exercises the slot handler with a full column set, checks one reconstructed blob and asserts finalized, non-optimistic metadata. The tests do not claim to change by-root lookup availability. Static review only.
