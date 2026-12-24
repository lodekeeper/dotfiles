#!/usr/bin/env bash
# ab.sh <first_n> <last_n> : interleaved attempts A,B per n; one enclave at a time
set -uo pipefail
E=/home/openclaw/.openclaw/workspace/memory/devnet-health/cl-interop-teku-ab
H=/tmp/teku-ab/harness/scripts/kurtosis/cl-interop
export LODESTAR_IMAGE=chainsafe/lodestar@sha256:02f7246389c8a7fb5f36bb4ba3f7d10e5ae37f747b3e6771f6d326a326221792
export EL_IMAGE=ethpandaops/geth@sha256:bf7abe989d78852403ad9143d7055f774729759a3ef9ffc8f58a5646424217d4
export PORT_BASE=27000
IMG_A=$(cat /tmp/teku-ab/img-A); IMG_B=$(cat /tmp/teku-ab/img-B)
memavail() { awk '/MemAvailable/{printf "%d", $2/1048576}' /proc/meminfo; }
summ() { # <outdir>
  local d=$1 lsbn=$(ls $1/metrics-*-lsbn.txt 2>/dev/null | tail -1) boot=$(ls $1/metrics-*-bootnode.txt 2>/dev/null | tail -1)
  g3=$(grep -ahE '^lodestar_peer_goodbye_received_total\{reason="Peer score too low"\}' $lsbn 2>/dev/null | awk "{print \$NF}")
  gb=$(grep -ahE '^lodestar_peer_goodbye_received_total\{reason="Peer score too low"\}' $boot 2>/dev/null | awk "{print \$NF}")
  pen=$(grep -ac "LODEKEEPER-DIAG adjustReputation" $d/bn2-teku.log 2>/dev/null)
  bad=$(grep -ac "LODEKEEPER-DIAG fetched block sig check valid=false" $d/bn2-teku.log 2>/dev/null)
  ok=$(grep -ac "LODEKEEPER-DIAG fetched block sig check valid=true" $d/bn2-teku.log 2>/dev/null)
  verdict=$(node -e 'try{const r=require(process.argv[1]);console.log(r.verdict??r.result??"?")}catch{console.log("no-result")}' $d/result.json 2>/dev/null)
  echo "verdict=$verdict goodbye250_bn3=${g3:-0} goodbye250_boot=${gb:-0} teku_penalties=$pen sigcheck_false=$bad sigcheck_true=$ok"
}
inject() { # <enclave> <logfile>: pause the Teku BN early for PAUSE_S so it misses blocks and fetches unknown parents by root
  local c="" s="" t0=$(date +%s)
  while [ -z "$c" ]; do c=$(docker ps --filter "network=kt-$1" --format '{{.Names}}' | grep '^cl-2-teku' | head -1); [ -n "$c" ] && break; sleep 2; [ $(( $(date +%s)-t0 )) -gt 900 ] && { echo "no teku bn container" >> $2; return; }; done
  while :; do s=$(docker exec $c curl -sf localhost:4000/eth/v1/beacon/headers/head 2>/dev/null | grep -oE '"slot":"[0-9]+"' | head -1 | grep -oE '[0-9]+'); [ "${s:-0}" -ge ${PAUSE_AT:-4} ] && break; sleep 2; [ $(( $(date +%s)-t0 )) -gt 900 ] && { echo "teku head never reached slot ${PAUSE_AT:-4}" >> $2; return; }; done
  docker pause $c >/dev/null && sleep ${PAUSE_S:-15} && docker unpause $c >/dev/null
  echo "$(date -u +%FT%TZ) paused $c at teku head slot $s for ${PAUSE_S:-15}s" >> $2
}
pinner() { # <enclave> <logfile>: restrict every container of the enclave to the PIN cpuset (CI runner has 4 vCPU)
  declare -A done_ids=()
  while :; do
    for id in $(docker ps -q --filter "network=kt-$1" 2>/dev/null); do
      [ -n "${done_ids[$id]:-}" ] && continue
      # only this enclave's own containers and the harness spammer, never shared kurtosis engine/proxy containers
      name=$(docker inspect -f '{{.Name}}' $id 2>/dev/null); eid=$(docker inspect -f '{{index .Config.Labels "com.kurtosistech.enclave-id"}}' $id 2>/dev/null)
      if [ "$name" != "/spamoor-$1" ] && { [ -z "$eid" ] || [ "$eid" = "<no value>" ]; }; then done_ids[$id]=skip; continue; fi
      docker update --cpuset-cpus "$PIN" $id >/dev/null 2>&1 && { done_ids[$id]=1; echo "$(date -u +%FT%TZ) pinned $(docker inspect -f '{{.Name}}' $id) to $PIN" >> $2; }
    done
    sleep 1
  done
}
for n in $(seq $1 $2); do for arm in A B; do
  m=$(memavail); if [ "$m" -lt 16 ]; then echo "$(date -u +%FT%TZ) STOP MemAvailable=${m}G < 16G before $arm-$n" | tee -a $E/runs.log; exit 3; fi
  img=$([ $arm = A ] && echo $IMG_A || echo $IMG_B); out=$E/$arm-$n; enc=tekuab-$arm-$n; mkdir -p $(dirname $out)
  echo "$(date -u +%FT%TZ) start $arm-$n enclave=$enc image=$img mem=${m}G" | tee -a $E/runs.log
  ( while sleep 30; do memavail; echo; done ) > $E/$arm-$n.memavail & sampler=$!
  injector=""; [ "${INJECT:-0}" = 1 ] && { inject $enc $E/$arm-$n.inject.log & injector=$!; }
  pin=""; [ -n "${PIN:-}" ] && { pinner $enc $E/$arm-$n.pin.log & pin=$!; }
  s=$(date +%s); OUT_DIR=$out ENCLAVE=$enc bash $H/run.sh teku $img $img fulu > $E/$arm-$n.run.log 2>&1; rc=$?
  [ -n "$injector" ] && { kill $injector 2>/dev/null; wait $injector 2>/dev/null; }
  [ -n "$pin" ] && { kill $pin 2>/dev/null; wait $pin 2>/dev/null; }
  kill $sampler 2>/dev/null; wait $sampler 2>/dev/null
  minmem=$(sort -n $E/$arm-$n.memavail | grep -v "^$" | head -1)
  gone=$(kurtosis enclave ls 2>/dev/null | grep -cw "$enc")
  echo "$(date -u +%FT%TZ) end   $arm-$n inject=${INJECT:-0} pin=${PIN:-none} rc=$rc $(( $(date +%s)-s ))s minMem=${minmem}G enclave_left=$gone $(summ $out)" | tee -a $E/runs.log
  [ "${minmem:-99}" -lt 16 ] && { echo "STOP min MemAvailable ${minmem}G < 16G during $arm-$n" | tee -a $E/runs.log; exit 3; }
done; done
