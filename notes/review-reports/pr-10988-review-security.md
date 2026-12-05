# PR #10988 security review

Reviewer: review-security
Reviewed commit: 823177c10a1bd66f6140d2b824bdb694d39865ce

## Verdict

No security vulnerabilities identified. No security blocker in this API-initialization/logging change.

## Scope and evidence

Verified the exact commit and its three changed files: `packages/cli/src/cmds/builder/apiServer.ts`, `packages/cli/src/cmds/builder/handler.ts`, and `packages/cli/test/unit/cmds/builder/apiServer.test.ts`. Read the complete supplied discussion snapshot; it contains no substantive review feedback yet.

- The readiness callback closes over the same `builderApi` variable used by the deferred API. It becomes ready only after `Builder.init` returns and that API is assigned (`handler.ts:160`, `handler.ts:168`, `handler.ts:199`). No request-controlled value determines readiness.
- The new hook only rejects requests with 503. It does not authorize or dispatch a protected operation. The status exemption uses the server-generated route-schema `operationId`, not a caller-supplied field (`apiServer.ts:63`). Unknown routes retain their existing handling.
- Generic Fastify body parsing/schema validation still precedes this `preHandler`. While unready, later route-codec parsing and authentication are not reached, but neither are API methods or their side effects. Ready requests continue through the existing parsing/authentication path. The deferred API's null check remains as a fallback (`apiServer.ts:123`). Inspected Fastify's sent-reply guard to confirm the early response prevents handler execution.
- The new debug message contains a fixed reason and trusted operation identifier, with no new raw request body or credential logging. Existing response logs, including info-level bid/block records and the slot/pubkey guards, remain in place (`apiServer.ts:72`). Other parsing/validation errors are not globally suppressed.
- Body limits, request/header timeouts, binding defaults, and cryptographic validation are unchanged.

## Verification boundary

Source-inspection review only. No tests, code changes, GitHub writes, or further agents; parent owns runtime verification. Unrelated pre-existing REST hardening is outside this review.
