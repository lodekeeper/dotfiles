Reviewer: review-wisdom
Reviewed commit: d8bcfd301bf15004046fe8f507fbf5fabecc39ef

Code quality is solid. The shared predicate keeps the matching-root EMPTY rule consistent across all three handlers without coupling their different error responses. Tests check that orphaned payloads require no column read and that the FULL case still returns data. No blocking findings. Static review of the four-file delta from da9632de74.
