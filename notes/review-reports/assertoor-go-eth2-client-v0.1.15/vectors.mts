import {writeFileSync} from "node:fs";
const {ssz} = await import("/home/openclaw/lodestar-bid-lookahead/packages/types/src/index.ts");
const toHex = (b: Uint8Array) => Buffer.from(b).toString("hex");
const fill = (n: number, v: number) => new Uint8Array(n).fill(v);

const requests = ssz.heze.ExecutionRequests.defaultValue();
requests.withdrawals.push({sourceAddress: fill(20, 1), validatorPubkey: fill(48, 2), amount: 3n});
requests.validatorPqRegistrations.push({sourceAddress: fill(20, 4), validatorPubkey: fill(48, 5), pqData: fill(80, 6), sweepThreshold: 7});
requests.builderPqRegistrations.push({sourceAddress: fill(20, 8), builderPubkey: fill(48, 9), pqData: fill(40, 10)});

const block = ssz.heze.SignedBeaconBlock.defaultValue();
block.message.slot = 100;
block.message.proposerIndex = 7;
block.message.body.graffiti = fill(32, 11);
block.message.body.parentExecutionRequests = requests;

const envelope = ssz.heze.SignedExecutionPayloadEnvelope.defaultValue();
envelope.message.executionRequests = requests;
envelope.message.builderIndex = 3;

const out = {
  block: {ssz: toHex(ssz.heze.SignedBeaconBlock.serialize(block)), messageRoot: toHex(ssz.heze.BeaconBlock.hashTreeRoot(block.message))},
  envelope: {ssz: toHex(ssz.heze.SignedExecutionPayloadEnvelope.serialize(envelope)), messageRoot: toHex(ssz.heze.ExecutionPayloadEnvelope.hashTreeRoot(envelope.message))},
};
writeFileSync("/tmp/assertoor-ab/vectors.json", JSON.stringify(out));
console.log(JSON.stringify({blockBytes: out.block.ssz.length / 2, envelopeBytes: out.envelope.ssz.length / 2, blockRoot: out.block.messageRoot, envelopeRoot: out.envelope.messageRoot}));
