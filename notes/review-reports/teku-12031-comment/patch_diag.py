import sys, re
root, arm = sys.argv[1], sys.argv[2]
p = f"{root}/networking/p2p/src/main/java/tech/pegasys/teku/networking/p2p/libp2p/LibP2PPeer.java"
s = open(p).read()
old = """    final boolean shouldDisconnect = reputationManager.adjustReputation(getAddress(), adjustment);
    if (shouldDisconnect) {"""
new = """    final boolean shouldDisconnect = reputationManager.adjustReputation(getAddress(), adjustment);
    if (adjustment == ReputationAdjustment.LARGE_PENALTY || adjustment == ReputationAdjustment.SMALL_PENALTY) {
      LOG.warn(
          "LODEKEEPER-DIAG adjustReputation peer={} adjustment={} shouldDisconnect={}",
          getId(),
          adjustment,
          shouldDisconnect,
          new Throwable("penalty caller"));
    }
    if (shouldDisconnect) {"""
assert s.count(old) == 1, "LibP2PPeer anchor"
open(p, "w").write(s.replace(old, new))
if arm != "A":
    sys.exit(0)
p = f"{root}/beacon/sync/src/main/java/tech/pegasys/teku/beacon/sync/gossip/blocks/RecentBlocksFetchService.java"
s = open(p).read()
old = """                              .flatMap(
                                  headState ->
                                      spec.getValidatorPubKey(
                                          headState, signedBeaconBlock.get().getProposerIndex()))
                              .map(
                                  proposerPublicKey ->
                                      blsSignatureVerifier.verify(
                                          proposerPublicKey,
                                          signingRootUtil.signingRootForSignBlock(
                                              beaconBlock.get(),
                                              recentChainData
                                                  .getForkInfo(
                                                      spec.computeEpochAtSlot(
                                                          signedBeaconBlock.get().getSlot()))
                                                  .orElseThrow()),
                                          signedBeaconBlock.get().getSignature()))"""
new = """                              .flatMap(
                                  headState ->
                                      spec.getValidatorPubKey(
                                              headState, signedBeaconBlock.get().getProposerIndex())
                                          .map(
                                              proposerPublicKey -> {
                                                final ForkInfo forkInfo =
                                                    recentChainData
                                                        .getForkInfo(
                                                            spec.computeEpochAtSlot(
                                                                signedBeaconBlock.get().getSlot()))
                                                        .orElseThrow();
                                                final Bytes signingRoot =
                                                    signingRootUtil.signingRootForSignBlock(
                                                        beaconBlock.get(), forkInfo);
                                                final boolean valid =
                                                    blsSignatureVerifier.verify(
                                                        proposerPublicKey,
                                                        signingRoot,
                                                        signedBeaconBlock.get().getSignature());
                                                LOG.warn(
                                                    "LODEKEEPER-DIAG fetched block sig check valid={} peer={} root={} slot={} proposer={} parent={} headStateSlot={} headStateLatestHeaderSlot={} validatorsInHeadState={} forkInfo={} signingRoot={} pubkey={} signature={}",
                                                    valid,
                                                    result.getPeer().map(Object::toString).orElse("none"),
                                                    signedBeaconBlock.get().getRoot(),
                                                    signedBeaconBlock.get().getSlot(),
                                                    signedBeaconBlock.get().getProposerIndex(),
                                                    signedBeaconBlock.get().getParentRoot(),
                                                    headState.getSlot(),
                                                    headState.getLatestBlockHeader().getSlot(),
                                                    headState.getValidators().size(),
                                                    forkInfo,
                                                    signingRoot,
                                                    proposerPublicKey,
                                                    signedBeaconBlock.get().getSignature());
                                                return valid;
                                              }))"""
assert s.count(old) == 1, "RecentBlocksFetchService anchor"
s = s.replace(old, new)
s = s.replace("import org.apache.tuweni.bytes.Bytes32;\n", "import org.apache.tuweni.bytes.Bytes;\nimport org.apache.tuweni.bytes.Bytes32;\n", 1)
s = s.replace("import tech.pegasys.teku.spec.datastructures.epbs.versions.gloas.PayloadAttestationMessage;\n", "import tech.pegasys.teku.spec.datastructures.epbs.versions.gloas.PayloadAttestationMessage;\nimport tech.pegasys.teku.spec.datastructures.state.ForkInfo;\n", 1)
open(p, "w").write(s)
