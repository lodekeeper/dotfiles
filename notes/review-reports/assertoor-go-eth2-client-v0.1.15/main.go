package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"

	"github.com/ethpandaops/go-eth2-client/spec/heze"
)

type vec struct {
	SSZ         string `json:"ssz"`
	MessageRoot string `json:"messageRoot"`
}

func main() {
	raw, _ := os.ReadFile("/tmp/assertoor-ab/vectors.json")
	var v struct{ Block, Envelope vec }
	if err := json.Unmarshal(raw, &v); err != nil {
		panic(err)
	}
	bb, _ := hex.DecodeString(v.Block.SSZ)
	block := &heze.SignedBeaconBlock{}
	if err := block.UnmarshalSSZ(bb); err != nil {
		fmt.Printf("block: DECODE FAIL: %v\n", err)
	} else {
		root, err := block.Message.HashTreeRoot()
		fmt.Printf("block: decoded slot=%d requests: withdrawals=%d validatorPQ=%d builderPQ=%d root_match=%v (err=%v)\n", block.Message.Slot, len(block.Message.Body.ParentExecutionRequests.Withdrawals), len(block.Message.Body.ParentExecutionRequests.ValidatorPQRegistrations), len(block.Message.Body.ParentExecutionRequests.BuilderPQRegistrations), hex.EncodeToString(root[:]) == v.Block.MessageRoot, err)
	}
	eb, _ := hex.DecodeString(v.Envelope.SSZ)
	env := &heze.SignedExecutionPayloadEnvelope{}
	if err := env.UnmarshalSSZ(eb); err != nil {
		fmt.Printf("envelope: DECODE FAIL: %v\n", err)
	} else {
		root, err := env.Message.HashTreeRoot()
		fmt.Printf("envelope: decoded builderIndex=%d root_match=%v (err=%v)\n", env.Message.BuilderIndex, hex.EncodeToString(root[:]) == v.Envelope.MessageRoot, err)
	}
}
