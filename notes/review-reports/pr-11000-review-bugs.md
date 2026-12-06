# PR #11000 functional review

Reviewer: review-bugs
Reviewed commit: 4464ca712b3ff421714cdf2c3593f2b9a11c2237
Scope: `packages/cli/src/cmds/builder/handler.ts` and its unit test only.

No functional bugs found.

- The exact-one-URL guard and JWT read/trim/extraction now run before the first keystore/password access in `loadBuilderKeypair`, before metrics setup, and before shutdown/resource setup. Errors therefore stop startup at the intended earlier point.
- The CLI supplies `execution.urls` as a coerced string array; its unchanged default contains one URL. An absent optional JWT still becomes `undefined`. Valid JWT parsing uses the unchanged helper and the resulting value is passed unchanged to engine initialization; no duplicate read remains.
- New tests use otherwise valid bidding arguments and intentionally omit the keystore/password. Asserting the exact URL-count error or the missing-JWT-file ENOENT demonstrates those operations occur before key loading. They directly cover the stated order change, rather than only testing a validator helper. No unsupported broader coverage claim is needed for malformed JWT contents or successful engine startup.
- Read all saved discussion bodies: only the current automated no-findings summary is present; inline comments and review bodies are empty. No separate current finding was skipped.

Source inspection only; no tests, source edits, GitHub writes, or further agents. Parent owns runtime validation.
