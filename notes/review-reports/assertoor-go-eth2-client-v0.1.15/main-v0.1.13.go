package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"

	"github.com/ethpandaops/go-eth2-client/spec/gloas"
	"github.com/ethpandaops/go-eth2-client/spec/heze"
)

type vec struct {
	SSZ string `json:"ssz"`
}

func main() {
	raw, _ := os.ReadFile("/tmp/assertoor-ab/vectors.json")
	var v struct{ Block, Envelope vec }
	if err := json.Unmarshal(raw, &v); err != nil {
		panic(err)
	}
	bb, _ := hex.DecodeString(v.Block.SSZ)
	if err := (&heze.SignedBeaconBlock{}).UnmarshalSSZ(bb); err != nil {
		fmt.Printf("block (heze.SignedBeaconBlock): DECODE FAIL: %v\n", err)
	} else {
		fmt.Println("block: decoded")
	}
	eb, _ := hex.DecodeString(v.Envelope.SSZ)
	// v0.1.13 has no heze envelope type; its heze ExecutionRequests is gloas.ExecutionRequests
	if err := (&gloas.SignedExecutionPayloadEnvelope{}).UnmarshalSSZ(eb); err != nil {
		fmt.Printf("envelope (gloas.SignedExecutionPayloadEnvelope): DECODE FAIL: %v\n", err)
	} else {
		fmt.Println("envelope: decoded")
	}
}
