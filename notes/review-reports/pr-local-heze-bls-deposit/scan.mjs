import fs from "node:fs";
import path from "node:path";
import {createRequire} from "node:module";
const require = createRequire("/home/openclaw/lodestar-heze-bls-deposit/node_modules/.pnpm/snappy@7.4.3/node_modules/snappy/package.json");
const snappy = require("/home/openclaw/lodestar-heze-bls-deposit/node_modules/.pnpm/snappy@7.4.3/node_modules/snappy/index.js");
const root = process.argv[2];
const forks = ["electra", "fulu", "gloas", "heze"];
const runners = ["epoch_processing", "operations", "sanity", "rewards", "finality", "random"];
const out = {};
for (const fork of forks) for (const runner of runners) {
  const rdir = path.join(root, fork, runner);
  if (!fs.existsSync(rdir)) continue;
  for (const handler of fs.readdirSync(rdir)) {
    const cdir = path.join(rdir, handler, "pyspec_tests");
    if (!fs.existsSync(cdir)) continue;
    for (const c of fs.readdirSync(cdir)) {
      const d = path.join(cdir, c);
      const cfgPath = path.join(d, "config.yaml"), pre = path.join(d, "pre.ssz_snappy");
      if (!fs.existsSync(cfgPath) || !fs.existsSync(pre)) continue;
      const m = fs.readFileSync(cfgPath, "utf8").match(new RegExp(`^${fork.toUpperCase()}_FORK_EPOCH:\\s*(\\d+)`, "m"));
      const cfgEpoch = m ? BigInt(m[1]) : null;
      const raw = snappy.uncompressSync(fs.readFileSync(pre));
      const stateEpoch = Buffer.from(raw).readBigUInt64LE(56);
      const key = `${fork} cfg=${cfgEpoch} state=${stateEpoch}`;
      if (cfgEpoch !== stateEpoch) (out[key] ??= []).push(`${runner}/${handler}/${c}`);
      else out[key] = out[key] ?? 0, typeof out[key] === "number" && out[key]++;
    }
  }
}
for (const [k, v] of Object.entries(out)) console.log(k, Array.isArray(v) ? `MISMATCH x${v.length}: ${v.slice(0, 6).join(", ")}` : `match x${v}`);
