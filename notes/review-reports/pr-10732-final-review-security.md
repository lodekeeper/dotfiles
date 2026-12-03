# PR #10732 — final-delta security review

Reviewer: review-security
Reviewed commit: c5df389f796d7c0d4cef6f500f776ef886e40241
Compared base: 34b075b351bc153ca3f8f0c2db6caecc5019f1d0

## Verdict

No security vulnerabilities identified. No security blocker to approval of this final delta.

## Scope and evidence

- Verified the exact base-to-head diff: only `packages/cli/src/cmds/builder/apiServer.ts` changes, raising the default body limit from 1 MiB to 5 MiB and updating the block-size explanation. The existing implementation was not re-reviewed.
- Checked all three supplied discussion surfaces. Nico requested accommodating slashings (`r4772942737`), and Marko explicitly chose 5 for JSON support (`r4777732683`). This change implements that agreed capacity choice.
- The new limit is a finite **5,242,880-byte transport body bound**, not merely a post-decode check. `RestApiServer` passes `opts.bodyLimit` into Fastify (`packages/beacon-node/src/api/rest/base.ts:97`). JSON uses Fastify's bounded default parser; SSZ uses `parseAs: "buffer"` without overriding that limit (`packages/api/src/utils/server/parser.ts:5`). Generated builder routes do not supply a larger route-specific limit.
- Inspected the installed Fastify 5.12.6 parser source: `rawBody` rejects a declared `Content-Length` above the limit, and also checks accumulated received bytes before retaining further chunks. Therefore omitting `Content-Length` or using chunked transfer does not remove enforcement. Parsing/deserialization only proceeds after this collection step.
- Slow-request protections are unchanged: both `requestTimeout` and `headersTimeout` remain set to `10_000` ms (`packages/cli/src/cmds/builder/apiServer.ts:47`). Binding defaults, authentication/validation paths, and logging behavior are also untouched by the delta.

## Verification boundary

Source inspection only for this reviewer; the parent owns targeted test execution. No code changes, GitHub writes, or additional resource-policy requirements introduced.
