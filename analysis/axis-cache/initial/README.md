# Exact incremental threat-cache experiment (NOT yet adopted)

**Original gate not met.** The fixed-work speedup was real on this small workload, but the median paired aggregate CPU throughput was **1.147×** in panel 1 and **1.163×** in panel 2; the requirement was at least **1.15× in both**. No rounding 1.147 up to a pass, no retrospective substitution of the favorable pooled average, and no claim about playing strength. The same candidate was frozen for independent replication, without tuning either it or this workload. Zero competitive matches.

## What changed vs the unchanged 5e2032aa snapshot

The stock rolling base-3 ray codes already identify a directional pattern for each color. At initialization compute the sum of the four direction scores and counts of ranks 2, 3 and 5 per cell and per color. An integer stores the raw score in 24 bits (four directions at maximum 4,000,000 gives 16,000,000, below 16,777,216) and three separate 3-bit count lanes (each at most 4). On placing/removing a stone the old ray update additionally subtracts each old direction's packed contribution and adds its new one. For readout it applies the **unchanged** aggregate bonus rules. It caches no forbidden move, no win adjudication, and no move order; the actual rule-specific checks, candidate frontier, tie breaks, branch widths, TT, time budget and root probes stay in place. A later change to per-axis maximum scores must re-check the packing bound. The 6,561×8-byte extra process table is shared read-only; each Search copy owns its own cell totals (3,600 bytes for 15×15, plus vector overhead). Table generation and initial sums are extra setup work. This is an exact performance change only at fixed work; in wall-limited use reaching different depths can change the move.

## Frozen evidence

`scope.json` SHA256 `0cd26dac5d4163bca0ce9e172f87bd6ce4bd40a3c0f661276289aeaca4a81df4`. PBrain stock `08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259` reproduced bytewise; candidate `627a723a7c1bf87f20910237785f933636827e0d2146062315e1a22b3177eea4`. No neural asset or external engine. Actual literal 12 boards, all measurements and hashes in `result.json` (SHA256 `c70f23414d3c1bb1a0d9eb96a667ec92c790bf8cb2bf7823f448c788a5008c32`).

- 12 predeclared 15×15 nonterminal positions; 3 each for Freestyle, Standard, Renju and Caro; 8/17/26 stones. Both side-to-move colors. Central 9×9 seeded generation; reject illegal, occupied or terminal placements, and reject final boards with a pre-existing immediate legal win, not boards with a favorable/slow result. Depth 4, five fresh serial alpha-beta searches for each board, four alternating A/B pairs per panel, 2 panels, pinned CPU 2. Warm processes; measured objects each have fresh caches/TT. Fixed mode bypasses time-dependent root certificates but honors normal terminal guards. Measurement includes construction of each Search and destruction/TT handling. 96 paired records, 47,335 alpha-beta nodes per complete 12-board sample, moves, scores, depths, nodes and signatures all identical.
- Pooled CPU time (stock / candidate): panel 1 **842.62 / 709.57 ms**, panel 2 **872.66 / 739.93 ms** (1.188× and 1.179× throughput). Median paired aggregate CPU: 1.147× and 1.163×. Fixed-work medians by rule (Freestyle / Standard / Renju / Caro): **1.189 / 1.081 / 1.224 / 1.217×**, then **1.167 / 1.240 / 1.151 / 1.234×**. Small individual samples ranged both ways, including a Freestyle ratio below 0.8. No cherry-picked subselection in the decision.
- Controlled generate/make/generate/unmake kernel **1.619×/1.400×** with identical output fingerprints; not equivalent to native search speed. Guard-enabled 175ms native timings, non-guard/non-ceiling aggregate NPS **1.185×/1.248×** (10 of 12 per panel, including terminal shortcuts that report positive depth). Sensitivity excluding very short completions: on the seven boards that actually used ≥100ms in both engines and were not capped, 1.185×/1.237×. This secondary subgroup cannot override the original gate. Standard seed j=0 and Renju j=2 completed one extra iteration in both panels. Renju j=0 did fewer total nodes in both timed runs, including one lower normalized NPS; in panel 2 CPU service differed. Clock choices need not be identical.
- Production PBrain, 200ms hard wall from BOARD send, explicit one thread, one warmed trial per board/build. **24/24 on time**; selected moves differed on two boards. These establish neither stronger play nor a general deadline guarantee.
- Separate restored-board oracle on 5/9/15/19/32 boards with all four rules, deterministic arbitrary make/unmake sequences: **1,125,696** cell/color score + rank-five checks against independently recomputed input rays; both builds produced identical aggregate fingerprints for **496,070** candidate entries (coordinates, scores, ordering, wins, blocks and legality). Included directed blocked-end, dual-three and overline shapes. The existing ray-code, search, forced-reply, Caro and threaded-guard native regressions also passed (`native-tests.txt`). No competitive matches.

## Reproduce without changing the checkout

From fresh scratch, D points to this directory; R to the matching frozen repo. GCC, Python standard library, one allowed CPU. Compiler and source paths can affect digests.

```sh
mkdir -p stock variant
cp -r "$R/src" stock/; cp -r "$R/src" variant/
(cd variant && git apply "$D/axis_cache.patch")
cp "$D/bench.cpp" .
for k in stock variant; do
  (cd "$k" && g++ -Isrc -O3 -std=c++17 -Wall -Wextra -Wpedantic -pthread src/main.cpp src/search.cpp src/board.cpp -o pbrain-gomoku && g++ -Isrc -O3 -std=c++17 -Wall -Wextra -Wpedantic -pthread ../bench.cpp src/board.cpp -o bench)
done
taskset -c 2 python3 "$D/gate.py" "$R" --work "$PWD"
python3 "$D/review.py"   # numerical review of the saved original receipt
```

Expected diagnostic hashes: stock `09b7b870d7b6787029eebc236b17e47fbb6c72e5a17d85d7203127ed8553d90e`, variant `1f41bce21b1f2260d2a2b7297d2e36c495d7228018c36612e35a8709b8158e14`. `bench layout` emits coordinates, `bench struct` runs the oracle; fixed/clock output columns: rule index, board index, thread CPU ns, wall ns, nodes, depth, score, x, y, fingerprint. No performance measurements were repeated after these results.
