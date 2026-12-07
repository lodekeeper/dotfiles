import ts from "/home/openclaw/lodestar-fc-comment-trim/node_modules/.pnpm/typescript@6.0.3/node_modules/typescript/lib/typescript.js";
import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const paths = ["bindings/src/fork-choice.js", "bindings/src/fork-choice.d.ts"];
function tokens(path) {
  const scanner = ts.createScanner(ts.ScriptTarget.Latest, true, ts.LanguageVariant.Standard, readFileSync(new URL(path, import.meta.url), "utf8"));
  const result = [];
  for (;;) {
    const kind = scanner.scan();
    if (kind === ts.SyntaxKind.EndOfFileToken) break;
    result.push([kind, scanner.getTokenText()]);
  }
  return result;
}
for (const path of paths) {
  const before = tokens(`before/${path}`);
  const after = tokens(`after/${path}`);
  assert.deepEqual(after, before, `non-comment token drift: ${path}`);
  console.log(`${path}: ${after.length} non-comment tokens identical`);
}
