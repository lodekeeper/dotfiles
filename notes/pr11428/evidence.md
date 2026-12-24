# Evidence for PR #11428 r5047483971 (PR head 6a59eb372f, base orb-devnet-1 c394fe54b0)

## Nico's comment (LEFT side, old line 134, on removed '// [New in PQ:EIP8558]'):
"@lodekeeper did we do this before anywhere, please double check"

## block.ts diff in PR
diff --git a/packages/beacon-node/src/chain/validation/block.ts b/packages/beacon-node/src/chain/validation/block.ts
index f47c699e8d..4b8ced034c 100644
--- a/packages/beacon-node/src/chain/validation/block.ts
+++ b/packages/beacon-node/src/chain/validation/block.ts
@@ -131,7 +131,6 @@ export async function validateGossipBlock(
     throw new BlockGossipError(GossipAction.IGNORE, {code: BlockErrorCode.ALREADY_KNOWN, root: blockRoot});
   }
 
-  // [New in PQ:EIP8558]
   // [REJECT] The block's signature counts are within the limits
   if (isForkPostIzar(fork) && !hasValidSignatureCounts((block as BeaconBlock<ForkPostIzar>).body)) {
     throw new BlockGossipError(GossipAction.REJECT, {
@@ -141,7 +140,6 @@ export async function validateGossipBlock(
     });
   }
 
-  // [New in PQ:EIP8558]
   // [REJECT] Each attestation has one signature for each set aggregation bit, and each attester slashing has one
   // signature for each attesting index
   if (isForkPostIzar(fork) && !hasOneSignaturePerAttester((block as BeaconBlock<ForkPostIzar>).body)) {
@@ -388,7 +386,7 @@ export async function validateGossipBlock(
 }
 
 /**
- * [New in PQ:EIP8558] `has_valid_signature_counts`: no SSZ type bounds the signatures of a block, so a block carries
+ * `has_valid_signature_counts`: no SSZ type bounds the signatures of a block, so a block carries
  * no more attestation signatures, and no more attester slashing signatures, than a block can.
  */
 export function hasValidSignatureCounts(body: BeaconBlockBody<ForkPostIzar>): boolean {
@@ -407,7 +405,7 @@ export function hasValidSignatureCounts(body: BeaconBlockBody<ForkPostIzar>): bo
 }
 
 /**
- * [New in PQ:EIP8558] `hasValidSignatureCounts` counts attesters, not signatures, so a block could still carry any
+ * `hasValidSignatureCounts` counts attesters, not signatures, so a block could still carry any
  * number of signatures without this check.
  */
 export function hasOneSignaturePerAttester(body: BeaconBlockBody<ForkPostIzar>): boolean {

## block.ts head 95-152
  95   // already know this block.
  96   // A block's hash tree root is identical to its header's, so the root is derived from the header
  97   // which is also used as potential equivocation evidence
  98   const signedBlockHeader = signedBlockToSignedHeader(config, signedBlock);
  99   const blockRoot = toRootHex(ssz.phase0.BeaconBlockHeader.hashTreeRoot(signedBlockHeader.message));
 100   if (chain.forkChoice.getBlockHexDefaultStatus(blockRoot) !== null) {
 101     throw new BlockGossipError(GossipAction.IGNORE, {code: BlockErrorCode.ALREADY_KNOWN, root: blockRoot});
 102   }
 103 
 104   // No need to check for badBlock
 105   // Gossip de-duplicates messages so we shouldn't be able to receive a bad block twice
 106 
 107   // [IGNORE] The block is the first block with valid signature received for the proposer for the slot, signed_beacon_block.message.slot.
 108   const proposerIndex = block.proposerIndex;
 109   if (chain.seenBlockProposers.isKnown(blockSlot, proposerIndex)) {
 110     if (chain.seenBlockProposers.isRepeatProposal(blockSlot, proposerIndex, blockRoot)) {
 111       if (chain.seenBlockProposers.hasBlockRoot(blockSlot, proposerIndex, blockRoot)) {
 112         // The root is known with a verified signature, e.g. from the header of a data column sidecar, and a valid
 113         // BLS signature of the same message by the same proposer is unique
 114         if (!chain.seenBlockProposers.hasBlockSignature(blockSlot, proposerIndex, blockRoot, signedBlock.signature)) {
 115           throw new BlockGossipError(GossipAction.REJECT, {
 116             code: BlockErrorCode.PROPOSAL_SIGNATURE_INVALID,
 117             slot: blockSlot,
 118             root: blockRoot,
 119           });
 120         }
 121       } else if (!chain.seenBlockProposers.isEquivocating(blockSlot, proposerIndex)) {
 122         await verifyBlockProposerSignature(chain, signedBlock, blockRoot, {verifyOnMainThread: false});
 123         chain.seenBlockProposers.observeBlockRoot(blockSlot, proposerIndex, blockRoot, signedBlockHeader);
 124       }
 125       throw new BlockGossipError(GossipAction.IGNORE, {
 126         code: BlockErrorCode.REPEAT_PROPOSAL,
 127         proposerIndex,
 128         root: blockRoot,
 129       });
 130     }
 131     throw new BlockGossipError(GossipAction.IGNORE, {code: BlockErrorCode.ALREADY_KNOWN, root: blockRoot});
 132   }
 133 
 134   // [REJECT] The block's signature counts are within the limits
 135   if (isForkPostIzar(fork) && !hasValidSignatureCounts((block as BeaconBlock<ForkPostIzar>).body)) {
 136     throw new BlockGossipError(GossipAction.REJECT, {
 137       code: BlockErrorCode.TOO_MANY_SIGNATURES,
 138       slot: blockSlot,
 139       root: blockRoot,
 140     });
 141   }
 142 
 143   // [REJECT] Each attestation has one signature for each set aggregation bit, and each attester slashing has one
 144   // signature for each attesting index
 145   if (isForkPostIzar(fork) && !hasOneSignaturePerAttester((block as BeaconBlock<ForkPostIzar>).body)) {
 146     throw new BlockGossipError(GossipAction.REJECT, {
 147       code: BlockErrorCode.WRONG_SIGNATURE_COUNT,
 148       slot: blockSlot,
 149       root: blockRoot,
 150     });
 151   }
 152 

## block.ts head 270-350 (regen + proposer sig)
 270   // [IGNORE] The block's parent (defined by block.parent_root) has been seen (via both gossip and non-gossip sources) (a client MAY queue blocks for processing once the parent block is retrieved).
 271   // [REJECT] The block's parent (defined by block.parent_root) passes validation.
 272   const parentEpoch = computeEpochAtSlot(parentBlock.slot);
 273   // The Izar upgrade redraws the proposers of its epoch, only a state of that epoch knows them
 274   const canUseParentState =
 275     blockEpoch - parentEpoch <= MIN_SEED_LOOKAHEAD &&
 276     !(isIzarUpgradeEpoch(config, blockEpoch) && parentEpoch < blockEpoch);
 277 
 278   const getValidationState = async () => {
 279     const getPreState = () =>
 280       chain.regen.getPreState(block, {dontTransferCache: true}, RegenCaller.validateGossipBlock);
 281     if (canUseParentState) {
 282       try {
 283         const parentState = await chain.regen.getState(parentBlock.stateRoot, RegenCaller.validateGossipBlock);
 284         chain.metrics?.gossipBlock.preStateSource.inc({source: "parentState"});
 285         return parentState;
 286       } catch {
 287         // if parent state is not in memory, we fall back to disk reload / dial-forward
 288         chain.metrics?.gossipBlock.preStateSource.inc({source: "fallbackPreState"});
 289         chain.logger.debug("Parent state not in memory, falling back to getPreState for gossip block validation", {
 290           slot: blockSlot,
 291           root: blockRoot,
 292           parentSlot: parentBlock.slot,
 293           parentRoot,
 294         });
 295         return getPreState();
 296       }
 297     }
 298     // parent is >1 epoch behind (deep skip) → beyond proposer-lookahead range, must dial forward
 299     chain.metrics?.gossipBlock.preStateSource.inc({source: "preState"});
 300     chain.logger.debug("Cannot use parent state for gossip block validation, dialing forward via getPreState", {
 301       slot: blockSlot,
 302       root: blockRoot,
 303       parentSlot: parentBlock.slot,
 304       parentRoot,
 305     });
 306     return getPreState();
 307   };
 308 
 309   const state = await getValidationState().catch(() => {
 310     throw new BlockGossipError(GossipAction.IGNORE, {code: BlockErrorCode.PARENT_BLOCK_UNKNOWN, parentRoot});
 311   });
 312 
 313   // in forky condition, make sure to populate ShufflingCache with regened state
 314   chain.shufflingCache.processState(state);
 315 
 316   // [REJECT] The block's execution payload timestamp is correct with respect to the slot
 317   // -- i.e. execution_payload.timestamp == compute_timestamp_at_slot(state, block.slot).
 318   if (isForkPostBellatrix(fork) && !isForkPostGloas(fork)) {
 319     if (!isExecutionBlockBodyType(block.body)) throw Error("Not execution block body type");
 320     const executionPayload = block.body.executionPayload;
 321     if (isStatePostBellatrix(state) && state.isExecutionStateType && state.isExecutionEnabled(block as BeaconBlock)) {
 322       const expectedTimestamp = computeTimeAtSlot(config, blockSlot, chain.genesisTime);
 323       if (executionPayload.timestamp !== computeTimeAtSlot(config, blockSlot, chain.genesisTime)) {
 324         throw new BlockGossipError(GossipAction.REJECT, {
 325           code: BlockErrorCode.INCORRECT_TIMESTAMP,
 326           slot: blockSlot,
 327           root: blockRoot,
 328           timestamp: executionPayload.timestamp,
 329           expectedTimestamp,
 330         });
 331       }
 332     }
 333   }
 334 
 335   // [REJECT] The proposer index is a valid validator index
 336   if (proposerIndex >= state.validatorCount) {
 337     throw new BlockGossipError(GossipAction.REJECT, {
 338       code: BlockErrorCode.UNKNOWN_PROPOSER,
 339       slot: blockSlot,
 340       root: blockRoot,
 341       proposerIndex,
 342     });
 343   }
 344 
 345   // [REJECT] The proposer signature, signed_beacon_block.signature, is valid with respect to the proposer_index pubkey.
 346   await verifyBlockProposerSignature(chain, signedBlock, blockRoot);
 347   chain.seenBlockProposers.observeBlockRoot(blockSlot, proposerIndex, blockRoot, signedBlockHeader);
 348 
 349   // [REJECT] The block is proposed by the expected proposer_index for the block's slot in the context of the current
 350   // shuffling (defined by parent_root/slot). If the proposer_index cannot immediately be verified against the expected

## block.ts head 386-423 (helpers)
 386 }
 387 
 388 /**
 389  * `has_valid_signature_counts`: no SSZ type bounds the signatures of a block, so a block carries
 390  * no more attestation signatures, and no more attester slashing signatures, than a block can.
 391  */
 392 export function hasValidSignatureCounts(body: BeaconBlockBody<ForkPostIzar>): boolean {
 393   let attesterSlashingSignatureCount = 0;
 394   for (const {attestation1, attestation2} of body.attesterSlashings) {
 395     attesterSlashingSignatureCount += attestation1.attestingIndices.length + attestation2.attestingIndices.length;
 396   }
 397   let attestationSignatureCount = attesterSlashingSignatureCount;
 398   for (const attestation of body.attestations) {
 399     attestationSignatureCount += attestation.aggregationBits.getTrueBitIndexes().length;
 400   }
 401   return (
 402     attestationSignatureCount <= MAX_ATTESTATION_SIGNATURES_PER_BLOCK &&
 403     attesterSlashingSignatureCount <= MAX_ATTESTER_SLASHING_SIGNATURES_PER_BLOCK
 404   );
 405 }
 406 
 407 /**
 408  * `hasValidSignatureCounts` counts attesters, not signatures, so a block could still carry any
 409  * number of signatures without this check.
 410  */
 411 export function hasOneSignaturePerAttester(body: BeaconBlockBody<ForkPostIzar>): boolean {
 412   return (
 413     body.attestations.every(
 414       ({aggregationBits, signature}) => signature.length === aggregationBits.getTrueBitIndexes().length
 415     ) &&
 416     body.attesterSlashings.every(
 417       ({attestation1, attestation2}) =>
 418         attestation1.signature.length === attestation1.attestingIndices.length &&
 419         attestation2.signature.length === attestation2.attestingIndices.length
 420     )
 421   );
 422 }
 423 

## git grep 'hasValidSignatureCounts' on head
packages/beacon-node/src/chain/validation/block.ts:135:  if (isForkPostIzar(fork) && !hasValidSignatureCounts((block as BeaconBlock<ForkPostIzar>).body)) {
packages/beacon-node/src/chain/validation/block.ts:392:export function hasValidSignatureCounts(body: BeaconBlockBody<ForkPostIzar>): boolean {
packages/beacon-node/src/chain/validation/block.ts:408: * `hasValidSignatureCounts` counts attesters, not signatures, so a block could still carry any
packages/beacon-node/src/sync/utils/downloadByRange.ts:35:import {hasOneSignaturePerAttester, hasValidSignatureCounts} from "../../chain/validation/block.js";
packages/beacon-node/src/sync/utils/downloadByRange.ts:738:      if (!hasValidSignatureCounts(body)) {
packages/beacon-node/src/sync/utils/downloadByRoot.ts:23:import {hasOneSignaturePerAttester, hasValidSignatureCounts} from "../../chain/validation/block.js";
packages/beacon-node/src/sync/utils/downloadByRoot.ts:366:    if (!hasValidSignatureCounts(body)) {
packages/beacon-node/test/unit/chain/validation/izar.test.ts:57:import {hasValidSignatureCounts} from "../../../../src/chain/validation/block.js";
packages/beacon-node/test/unit/chain/validation/izar.test.ts:416:      expect(hasValidSignatureCounts(body)).toBe(true);
packages/beacon-node/test/unit/chain/validation/izar.test.ts:421:      expect(hasValidSignatureCounts(body)).toBe(false);
packages/beacon-node/test/unit/chain/validation/izar.test.ts:428:      expect(hasValidSignatureCounts(body)).toBe(true);
packages/beacon-node/test/unit/chain/validation/izar.test.ts:430:      expect(hasValidSignatureCounts(body)).toBe(false);
src/state_transition/block/process_operations.zig:194:pub fn hasValidSignatureCounts(body: *const ForkTypes(.izar).BeaconBlockBody.Type) bool {
src/state_transition/block/process_operations.zig:213:    if (!hasValidSignatureCounts(body)) try Diagnostics.fail(

## git grep 'hasOneSignaturePerAttester' on head
packages/beacon-node/src/chain/validation/block.ts:145:  if (isForkPostIzar(fork) && !hasOneSignaturePerAttester((block as BeaconBlock<ForkPostIzar>).body)) {
packages/beacon-node/src/chain/validation/block.ts:411:export function hasOneSignaturePerAttester(body: BeaconBlockBody<ForkPostIzar>): boolean {
packages/beacon-node/src/sync/utils/downloadByRange.ts:35:import {hasOneSignaturePerAttester, hasValidSignatureCounts} from "../../chain/validation/block.js";
packages/beacon-node/src/sync/utils/downloadByRange.ts:741:      if (!hasOneSignaturePerAttester(body)) {
packages/beacon-node/src/sync/utils/downloadByRoot.ts:23:import {hasOneSignaturePerAttester, hasValidSignatureCounts} from "../../chain/validation/block.js";
packages/beacon-node/src/sync/utils/downloadByRoot.ts:374:    if (!hasOneSignaturePerAttester(body)) {

## git grep 'TOO_MANY_SIGNATURES' on head
packages/beacon-node/src/chain/errors/attesterSlashingError.ts:11:  TOO_MANY_SIGNATURES = "ATTESTATION_SLASHING_ERROR_TOO_MANY_SIGNATURES",
packages/beacon-node/src/chain/errors/attesterSlashingError.ts:19:  | {code: AttesterSlashingErrorCode.TOO_MANY_SIGNATURES; signatureCount: number};
packages/beacon-node/src/chain/errors/blockError.ts:82:  TOO_MANY_SIGNATURES = "BLOCK_ERROR_TOO_MANY_SIGNATURES",
packages/beacon-node/src/chain/errors/blockError.ts:166:  | {code: BlockErrorCode.TOO_MANY_SIGNATURES; slot: Slot; root: RootHex}
packages/beacon-node/src/chain/pq/telemetry/cl.ts:1052:  BlockErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/src/chain/validation/attesterSlashing.ts:119:      code: AttesterSlashingErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/src/chain/validation/block.ts:137:      code: BlockErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/src/sync/range/chain.ts:632:          case DownloadByRangeErrorCode.TOO_MANY_SIGNATURES:
packages/beacon-node/src/sync/unknownBlock.ts:1329:          case DownloadByRootErrorCode.TOO_MANY_SIGNATURES:
packages/beacon-node/src/sync/unknownBlock.ts:2210:            errorCode === DownloadByRootErrorCode.TOO_MANY_SIGNATURES ||
packages/beacon-node/src/sync/unknownBlock.ts:2219:            errorCode === DownloadByRootErrorCode.TOO_MANY_SIGNATURES ||
packages/beacon-node/src/sync/utils/downloadByRange.ts:739:        throw new DownloadByRangeError({code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES, slot});
packages/beacon-node/src/sync/utils/downloadByRange.ts:1083:  TOO_MANY_SIGNATURES = "DOWNLOAD_BY_RANGE_ERROR_TOO_MANY_SIGNATURES",
packages/beacon-node/src/sync/utils/downloadByRange.ts:1143:      code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES | DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT;
packages/beacon-node/src/sync/utils/downloadByRoot.ts:368:        code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/src/sync/utils/downloadByRoot.ts:492:  TOO_MANY_SIGNATURES = "DOWNLOAD_BY_ROOT_ERROR_TOO_MANY_SIGNATURES",
packages/beacon-node/src/sync/utils/downloadByRoot.ts:575:      code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES | DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT;
packages/beacon-node/test/unit/chain/validation/izar.test.ts:487:        AttesterSlashingErrorCode.TOO_MANY_SIGNATURES
packages/beacon-node/test/unit/sync/range/chain.test.ts:871:    {code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES, slot: 0},
packages/beacon-node/test/unit/sync/unknownBlock.test.ts:1579:        code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts:498:      code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES,
packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts:170:        code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES,

## git grep 'WRONG_SIGNATURE_COUNT' on head
packages/beacon-node/src/chain/errors/blockError.ts:84:  WRONG_SIGNATURE_COUNT = "BLOCK_ERROR_WRONG_SIGNATURE_COUNT",
packages/beacon-node/src/chain/errors/blockError.ts:167:  | {code: BlockErrorCode.WRONG_SIGNATURE_COUNT; slot: Slot; root: RootHex}
packages/beacon-node/src/chain/pq/telemetry/cl.ts:1053:  BlockErrorCode.WRONG_SIGNATURE_COUNT,
packages/beacon-node/src/chain/validation/block.ts:147:      code: BlockErrorCode.WRONG_SIGNATURE_COUNT,
packages/beacon-node/src/sync/range/chain.ts:633:          case DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT:
packages/beacon-node/src/sync/unknownBlock.ts:1330:          case DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT:
packages/beacon-node/src/sync/unknownBlock.ts:2211:            errorCode === DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT
packages/beacon-node/src/sync/unknownBlock.ts:2220:            errorCode === DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT
packages/beacon-node/src/sync/utils/downloadByRange.ts:742:        throw new DownloadByRangeError({code: DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT, slot});
packages/beacon-node/src/sync/utils/downloadByRange.ts:1085:  WRONG_SIGNATURE_COUNT = "DOWNLOAD_BY_RANGE_ERROR_WRONG_SIGNATURE_COUNT",
packages/beacon-node/src/sync/utils/downloadByRange.ts:1143:      code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES | DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT;
packages/beacon-node/src/sync/utils/downloadByRoot.ts:376:        code: DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT,
packages/beacon-node/src/sync/utils/downloadByRoot.ts:494:  WRONG_SIGNATURE_COUNT = "DOWNLOAD_BY_ROOT_ERROR_WRONG_SIGNATURE_COUNT",
packages/beacon-node/src/sync/utils/downloadByRoot.ts:575:      code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES | DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT;
packages/beacon-node/test/unit/chain/validation/block.test.ts:150:          type: {code: BlockErrorCode.WRONG_SIGNATURE_COUNT},
packages/beacon-node/test/unit/sync/range/chain.test.ts:872:    {code: DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT, slot: 0},
packages/beacon-node/test/unit/sync/unknownBlock.test.ts:1575:      {attesters: 1, signatures: 0, code: DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT},
packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts:492:    {name: "one signature short", attesters: 2, signatures: 1, code: DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT},
packages/beacon-node/test/unit/sync/utils/downloadByRange.test.ts:493:    {name: "one signature extra", attesters: 2, signatures: 3, code: DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT},
packages/beacon-node/test/unit/sync/utils/downloadByRoot.test.ts:164:      {attesters: 1, signatures: 2, signed: true, code: DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT},

## git grep 'validateGossipBlock(' on head
packages/beacon-node/src/api/impl/beacon/blocks/index.ts:202:            await validateGossipBlock(config, chain, signedBlock, fork);
packages/beacon-node/src/chain/validation/block.ts:47:export async function validateGossipBlock(
packages/beacon-node/src/network/processor/gossipHandlers.ts:254:      const {skippedSlots} = await validateGossipBlock(config, chain, signedBlock, fork);
packages/beacon-node/test/spec/utils/gossipValidation.ts:802:      await validateGossipBlock(chain.config, chain, signedBlock, fork);
packages/beacon-node/test/unit/chain/validation/block.test.ts:92:    await expect(validateGossipBlock(gloasConfig, chain, block, ForkName.gloas)).rejects.toMatchObject({
packages/beacon-node/test/unit/chain/validation/block.test.ts:129:        validateGossipBlock(izarConfig, chain, getBlock(), ForkName.izar),
packages/beacon-node/test/unit/chain/validation/block.test.ts:148:        await expect(validateGossipBlock(izarConfig, chain, signedBlock, ForkName.izar)).rejects.toMatchObject({
packages/beacon-node/test/unit/chain/validation/block.test.ts:161:      validateGossipBlock(config, chain, signedBlock, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:175:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:185:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:211:        validateGossipBlock(gloasConfig, chain, signedBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:235:        validateGossipBlock(gloasConfig, chain, conflictingBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:269:        validateGossipBlock(gloasConfig, chain, conflictingBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:298:        validateGossipBlock(gloasConfig, chain, conflictingBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:329:        validateGossipBlock(gloasConfig, chain, conflictingBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:359:        validateGossipBlock(gloasConfig, chain, additionalBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:385:          validateGossipBlock(gloasConfig, chain, signedBlock, ForkName.gloas),
packages/beacon-node/test/unit/chain/validation/block.test.ts:408:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:421:    const promise = validateGossipBlock(config, chain, job, ForkName.phase0);
packages/beacon-node/test/unit/chain/validation/block.test.ts:436:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:451:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:467:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:486:      validateGossipBlock(config, chain, job, ForkName.phase0),
packages/beacon-node/test/unit/chain/validation/block.test.ts:504:    await validateGossipBlock(config, chain, job, ForkName.phase0);
packages/beacon-node/test/unit/chain/validation/block.test.ts:520:    await validateGossipBlock(upgradeConfig, chain, job, ForkName.phase0);
packages/beacon-node/test/unit/chain/validation/block.test.ts:536:    await validateGossipBlock(config, chain, job, ForkName.phase0);
packages/beacon-node/test/unit/chain/validation/block.test.ts:558:    await validateGossipBlock(config, chain, deepJob, ForkName.phase0);
packages/beacon-node/test/unit/chain/validation/block.test.ts:585:      validateGossipBlock(denebConfig, chain, job, ForkName.deneb),
packages/beacon-node/test/unit/chain/validation/block.test.ts:609:    await validateGossipBlock(denebConfig, chain, job, ForkName.deneb);
specrefs/functions.yml:19087:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19166:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19275:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19372:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19474:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19576:      search: "export async function validateGossipBlock("
specrefs/functions.yml:19685:      search: "export async function validateGossipBlock("

## git grep 'assertValidSignatureCounts' on head
src/state_transition/block/process_operations.zig:57:    if (comptime fork.gte(.izar)) try assertValidSignatureCounts(&body.inner, opts.diagnostics);
src/state_transition/block/process_operations.zig:212:fn assertValidSignatureCounts(body: *const ForkTypes(.izar).BeaconBlockBody.Type, diag: ?*Diagnostics) !void {

## spec validate_beacon_block_gossip#izar (specrefs/functions.yml 19792-19850)
19792 - name: validate_beacon_block_gossip#izar
19793   sources: []
19794   spec: |
19795     <spec fn="validate_beacon_block_gossip" fork="izar" hash="a615d035">
19796     def validate_beacon_block_gossip(
19797         seen: Seen,
19798         store: Store,
19799         signed_beacon_block: SignedBeaconBlock,
19800         current_time_ms: Uint64,
19801     ) -> None:
19802         """
19803         Validate a SignedBeaconBlock for gossip propagation.
19804         Raises GossipIgnore or GossipReject on validation failure.
19805         """
19806         block = signed_beacon_block.message
19807         bid = block.body.signed_execution_payload_bid.message
19808 
19809         # [IGNORE] The block is the first block with valid signature received for the slot and proposer
19810         proposer_slot_key = (block.slot, block.proposer_index)
19811         if proposer_slot_key in seen.proposer_slots:
19812             raise GossipIgnore("block is not the first valid block for this slot and proposer")
19813 
19814         # [IGNORE] The block is not from a future slot
19815         # (MAY be queued for processing at the appropriate slot)
19816         if is_future_slot(store, block.slot, current_time_ms):
19817             raise GossipIgnore("block is from a future slot")
19818 
19819         # [IGNORE] The block is from a slot greater than the latest finalized slot
19820         # (MAY choose to validate and store such blocks for additional purposes
19821         # -- e.g. slashing detection, archive nodes, etc)
19822         finalized_slot = compute_start_slot_at_epoch(store.finalized_checkpoint.epoch)
19823         if block.slot <= finalized_slot:
19824             raise GossipIgnore("block is not from a slot greater than the latest finalized slot")
19825 
19826         # [New in Izar:EIP8558]
19827         # [REJECT] The block's signature counts are within the limits
19828         if not has_valid_signature_counts(block.body):
19829             raise GossipReject("too many signatures")
19830 
19831         # [New in Izar:EIP8558]
19832         # [REJECT] Each attestation has one signature for each set aggregation bit
19833         for attestation in block.body.attestations:
19834             if len(attestation.signature) != get_set_bit_count(attestation.aggregation_bits):
19835                 raise GossipReject("attestation has the wrong number of signatures")
19836 
19837         # [New in Izar:EIP8558]
19838         # [REJECT] Each attester slashing has one signature for each attesting index
19839         for attester_slashing in block.body.attester_slashings:
19840             attestation_1 = attester_slashing.attestation_1
19841             attestation_2 = attester_slashing.attestation_2
19842             for number, indexed_attestation in enumerate((attestation_1, attestation_2), start=1):
19843                 if len(indexed_attestation.signature) != len(indexed_attestation.attesting_indices):
19844                     raise GossipReject(
19845                         f"attester slashing attestation {number} has the wrong number of signatures"
19846                     )
19847 
19848         # [IGNORE] The block's parent has been seen (via gossip or non-gossip sources)
19849         # (MAY be queued until parent is retrieved)
19850         if block.parent_root not in store.blocks:

## spec process_operations#izar
- name: process_operations#izar
  sources: []
  spec: |
    <spec fn="process_operations" fork="izar" hash="3976f609">
    def process_operations(state: BeaconState, body: BeaconBlockBody, parent_slot: Slot) -> None:
        def for_ops(operations: Sequence[Any], fn: Callable[..., None], *args: Any) -> None:
            for operation in operations:
                fn(state, operation, *args)

        # [New in Izar:EIP8558]
        assert has_valid_signature_counts(body)

        for_ops(body.proposer_slashings, process_proposer_slashing)
        for_ops(body.attester_slashings, process_attester_slashing)
        for_ops(body.attestations, process_attestation, parent_slot)

## process_operations.zig 50-60, 190-220
  50             .{ max_deposits, body.inner.deposits.items.len },
  51         );
  52     }
  53 
  54     const current_epoch = epoch_cache.epoch;
  55 
  56     // No SSZ type bounds the signatures of a block
  57     if (comptime fork.gte(.izar)) try assertValidSignatureCounts(&body.inner, opts.diagnostics);
  58 
  59     {
  60         const timer = time.start(io);
 190 
 191 /// `has_valid_signature_counts`: a block carries no more attestation signatures,
 192 /// counting those of its attester slashings, and no more attester slashing signatures than a
 193 /// block can. Block processing and the `beacon_block` gossip topic both check it.
 194 pub fn hasValidSignatureCounts(body: *const ForkTypes(.izar).BeaconBlockBody.Type) bool {
 195     const slashing_count = attesterSlashingSignatureCount(body);
 196     var attestation_count: u64 = slashing_count;
 197     for (body.attestations.items) |*attestation| {
 198         attestation_count += setBitCount(&attestation.aggregation_bits);
 199     }
 200     return attestation_count <= preset.MAX_ATTESTATION_SIGNATURES_PER_BLOCK and
 201         slashing_count <= preset.MAX_ATTESTER_SLASHING_SIGNATURES_PER_BLOCK;
 202 }
 203 
 204 fn attesterSlashingSignatureCount(body: *const ForkTypes(.izar).BeaconBlockBody.Type) u64 {
 205     var count: u64 = 0;
 206     for (body.attester_slashings.items) |*slashing| {
 207         count += slashing.attestation_1.attesting_indices.items.len + slashing.attestation_2.attesting_indices.items.len;
 208     }
 209     return count;
 210 }
 211 
 212 fn assertValidSignatureCounts(body: *const ForkTypes(.izar).BeaconBlockBody.Type, diag: ?*Diagnostics) !void {
 213     if (!hasValidSignatureCounts(body)) try Diagnostics.fail(
 214         diag,
 215         error.InvalidSignatureCounts,
 216         "attester_slashing_signatures={d} max_attestation_signatures={d} max_attester_slashing_signatures={d}",
 217         .{ attesterSlashingSignatureCount(body), preset.MAX_ATTESTATION_SIGNATURES_PER_BLOCK, preset.MAX_ATTESTER_SLASHING_SIGNATURES_PER_BLOCK },
 218     );
 219 }
 220 

## process_attestation_altair.zig 280-295
 278     allocator: Allocator,
 279     io: std.Io,
 280     config: *const BeaconConfig,
 281     epoch_cache: *const EpochCache,
 282     attestation: *const ForkTypes(.izar).Attestation.Type,
 283     attesting_indices: []const ValidatorIndex,
 284     verify_signature: bool,
 285     stats: ?*AttestationSignatureStats,
 286     diag: ?*Diagnostics,
 287 ) !void {
 288     const signatures = attestation.signature.items;
 289     if (signatures.len != attesting_indices.len) try Diagnostics.fail(
 290         diag,
 291         error.InvalidAttestationSignatureCount,
 292         "slot={d} attesters={d} signatures={d}",
 293         .{ attestation.data.slot, attesting_indices.len, signatures.len },
 294     );
 295     if (!verify_signature) return;

## validate_indexed_attestation.zig 51-58
  51     if (comptime fork.gte(.izar)) {
  52         // One XMSS signature for each index, in the same order.
  53         // The count is checked even when signatures are not verified.
  54         const signatures = indexed_attestation.signature.items;
  55         if (signatures.len != indices.len) {
  56             try Diagnostics.fail(diag, invalid, field ++ ".signature indices={d} signatures={d}", .{ indices.len, signatures.len });
  57         }
  58         if (!verify_signature) return;

## downloadByRange.ts 725-745 / downloadByRoot.ts 362-381
 725   for (let i = 0; i < blocks.length; i++) {
 726     const block = blocks[i];
 727     const slot = block.message.slot;
 728     const fork = config.getForkName(slot);
 729     if (
 730       rejectAttesterSlashings &&
 731       block.message.body.attesterSlashings.length > 0 &&
 732       attesterSlashingsDisabledAtSlot(config, slot)
 733     ) {
 734       throw new DownloadByRangeError({code: DownloadByRangeErrorCode.ATTESTER_SLASHINGS_DISABLED, slot});
 735     }
 736     if (isForkPostIzar(fork)) {
 737       const {body} = (block as SignedBeaconBlock<ForkPostIzar>).message;
 738       if (!hasValidSignatureCounts(body)) {
 739         throw new DownloadByRangeError({code: DownloadByRangeErrorCode.TOO_MANY_SIGNATURES, slot});
 740       }
 741       if (!hasOneSignaturePerAttester(body)) {
 742         throw new DownloadByRangeError({code: DownloadByRangeErrorCode.WRONG_SIGNATURE_COUNT, slot});
 743       }
 744     }
 745     if (isForkPostDeneb(fork)) {
 362   }
 363   // After the signature check for the same reason
 364   if (isForkPostIzar(fork)) {
 365     const {body} = (block as SignedBeaconBlock<ForkPostIzar>).message;
 366     if (!hasValidSignatureCounts(body)) {
 367       throw new DownloadByRootError({
 368         code: DownloadByRootErrorCode.TOO_MANY_SIGNATURES,
 369         peer: prettyPrintPeerIdStr(peerIdStr),
 370         slot,
 371         blockRoot: blockRootHex,
 372       });
 373     }
 374     if (!hasOneSignaturePerAttester(body)) {
 375       throw new DownloadByRootError({
 376         code: DownloadByRootErrorCode.WRONG_SIGNATURE_COUNT,
 377         peer: prettyPrintPeerIdStr(peerIdStr),
 378         slot,
 379         blockRoot: blockRootHex,
 380       });
 381     }

## api/impl/beacon/blocks/index.ts 190-210
 190       // Block was already imported, e.g. published again by the validator client or received via gossip
 191       chain.logger.debug("Ignoring already-known block during publishing", valLogMeta);
 192       return;
 193     }
 194 
 195     switch (broadcastValidation) {
 196       case routes.beacon.BroadcastValidation.gossip: {
 197         try {
 198           if (blockLocallyProduced) {
 199             // Block production does not cover the proposer signature, the validator client signs the block
 200             await verifyBlockProposerSignature(chain, signedBlock, blockRoot);
 201           } else {
 202             await validateGossipBlock(config, chain, signedBlock, fork);
 203           }
 204         } catch (error) {
 205           if (error instanceof BlockGossipError) {
 206             switch (error.type.code) {
 207               case BlockErrorCode.ALREADY_KNOWN:
 208                 // Block has already been seen, e.g. via gossip racing the publish API. Benign.
 209                 chain.logger.debug("Ignoring already-known block during publishing", valLogMeta);
 210                 return;

## gossipHandlers.ts 245-258
 245       delaySec,
 246       recvToValLatency,
 247     };
 248 
 249     logger.debug("Received gossip block", {...logCtx});
 250 
 251     chain.seenBlockInputCache.markValidatingBlock(blockRootHex);
 252 
 253     try {
 254       const {skippedSlots} = await validateGossipBlock(config, chain, signedBlock, fork);
 255       const blockInput = cacheSignatureVerifiedBlock(signedBlock, blockRootHex, fork, peerIdStr, seenTimestampSec);
 256 
 257       const blockInputMeta = blockInput.getLogMeta();
 258 

## git log -S hasValidSignatureCounts on base
fd7e48dc75 fix: reject izar blocks with invalid signature counts in sync (#11410)
4592f352cf fix: reject izar gossip blocks with a wrong number of signatures (#11399)
8ab3c6cf5f feat: implement pq-orbit for orb-devnet-0 (#11176)

## tags on unstable (packages)
packages/state-transition/src/cache/epochTransitionCache.ts:314:    //     and validator.effective_balance >= MAX_EFFECTIVE_BALANCE # [Modified in Electra]
packages/types/src/bellatrix/sszTypes.ts:154:    latestExecutionPayloadHeader: ExecutionPayloadHeader, // [New in Merge]
packages/types/src/capella/sszTypes.ts:179:    latestExecutionPayloadHeader: ExecutionPayloadHeader, // [Modified in Capella]
packages/types/src/capella/sszTypes.ts:181:    nextWithdrawalIndex: WithdrawalIndex, // [New in Capella]
packages/types/src/capella/sszTypes.ts:182:    nextWithdrawalValidatorIndex: ValidatorIndex, // [New in Capella]
packages/types/src/capella/sszTypes.ts:184:    historicalSummaries: HistoricalSummaries, // [New in Capella]
packages/types/src/heze/sszTypes.ts:147:  // [Modified in Heze:EIP8015] gaps keep the surviving generalized indices stable
packages/types/src/heze/sszTypes.ts:159:  // [Modified in Heze:EIP8015] gaps keep the surviving generalized indices stable

## tags remaining on PR head (packages+src)
packages/state-transition/src/cache/epochTransitionCache.ts:314:    //     and validator.effective_balance >= MAX_EFFECTIVE_BALANCE # [Modified in Electra]
packages/types/src/bellatrix/sszTypes.ts:154:    latestExecutionPayloadHeader: ExecutionPayloadHeader, // [New in Merge]
packages/types/src/capella/sszTypes.ts:179:    latestExecutionPayloadHeader: ExecutionPayloadHeader, // [Modified in Capella]
packages/types/src/capella/sszTypes.ts:181:    nextWithdrawalIndex: WithdrawalIndex, // [New in Capella]
packages/types/src/capella/sszTypes.ts:182:    nextWithdrawalValidatorIndex: ValidatorIndex, // [New in Capella]
packages/types/src/capella/sszTypes.ts:184:    historicalSummaries: HistoricalSummaries, // [New in Capella]
packages/types/src/heze/sszTypes.ts:147:  // [Modified in Heze:EIP8015] gaps keep the surviving generalized indices stable
packages/types/src/heze/sszTypes.ts:159:  // [Modified in Heze:EIP8015] gaps keep the surviving generalized indices stable
packages/types/src/izar/sszTypes.ts:302:  // [Modified in Izar:EIP8390:EIP8530] gaps keep the surviving generalized indices stable
packages/types/src/izar/sszTypes.ts:349:  // [Modified in Izar:EIP8390:EIP8530:EIP8558] gaps keep the surviving generalized indices stable
src/state_transition/cache/epoch_transition_cache.zig:173:        //     and validator.effective_balance >= MAX_EFFECTIVE_BALANCE # [Modified in Electra]

## tag count on base orb-devnet-1 (packages+src)
83

## bindings grep for signature count exposure
(none above = not exposed)

## pre-Izar presets
packages/params/src/presets/mainnet.ts:123:  MAX_ATTESTER_SLASHINGS_ELECTRA: 1,
packages/params/src/presets/mainnet.ts:124:  MAX_ATTESTATIONS_ELECTRA: 8,
