@nflaig metrics from ensi's two Hoodi test nodes, `nogroup-rs2000-2` and `nogroup-rs2000-3` (~200 peers each).

The IDONTWANT panels are on **Lodestar - debug gossipsub**, row "Gossipsub - control debug" ("IDONTWANT sent / received"). They are not on **Lodestar - networking**. The screenshots below come from that dashboard.

Timeline (UTC):
- 12-07 22:16 to 12-09 05:59: rs2000-2 on this branch, rs2000-3 on unstable, custody 4
- 12-09 06:00 to 12-10 05:42: builds swapped, custody 4
- since 12-10 05:42: both are supernodes (custody 128), rs2000-3 on the branch, not swapped yet

**Duplicates per unique message**, unstable -> branch. This is duplicates / (received - duplicates) over each window, starting at least 1h after a restart.

| topic | run 1 (branch on -2) | run 2 (branch on -3) | supernode (branch on -3) |
|---|---|---|---|
| beacon_block | 4.42 -> 3.62 (-18%) | 5.40 -> 3.40 (-37%) | 6.23 -> 4.60 (-26%) |
| data_column_sidecar | 7.68 -> 5.88 (-23%) | 7.07 -> 7.17 (+1%) | 10.73 -> 8.91 (-17%) |
| beacon_attestation | 4.96 -> 5.22 (+5%) | 5.87 -> 5.58 (-5%) | 5.48 -> 5.30 (-3%) |
| beacon_aggregate_and_proof | 1.12 -> 1.05 (-6%) | 1.04 -> 1.05 (+1%) | 1.20 -> 1.02 (-14%) |

IDONTWANT sent goes from 2.4 to 5.1/s and from 2.3 to 5.1/s in the two custody 4 runs, about 2.1x. As supernodes it goes from 37 to 63/s.

Blocks drop with the branch in both runs. Columns dropped in run 1 but not in run 2, so the ~12% in the description is the average of a mixed result. The supernode run isn't swapped yet, and aggregates, which this change doesn't touch, also moved -14% there. I'd treat its column number as host noise until the builds are swapped.

In the screenshots, the step at 12-09 06:00 is the swap and the jump at 12-10 06:00 is the switch to supernode.

**rs2000-2** (branch first)
![rs2000-2 duplicates](https://raw.githubusercontent.com/lodekeeper/lodestar/9696e2889b6277454e9859d147435c30929aca9d/pr-11106/dup_rs2000-2.png)
![rs2000-2 IDONTWANT](https://raw.githubusercontent.com/lodekeeper/lodestar/9696e2889b6277454e9859d147435c30929aca9d/pr-11106/idontwant_rs2000-2.png)

**rs2000-3** (branch second)
![rs2000-3 duplicates](https://raw.githubusercontent.com/lodekeeper/lodestar/9696e2889b6277454e9859d147435c30929aca9d/pr-11106/dup_rs2000-3.png)
![rs2000-3 IDONTWANT](https://raw.githubusercontent.com/lodekeeper/lodestar/9696e2889b6277454e9859d147435c30929aca9d/pr-11106/idontwant_rs2000-3.png)
