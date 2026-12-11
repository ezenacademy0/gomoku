# Original axis-cache replication: exact work, incomplete workload coverage

The second independent test did **not** pass its complete preregistered gate. The two CPU speed thresholds and every fixed-work and structural parity check passed. But six apparently quiet starting positions still had a fork recognized after just one searched node; they were kept, not substituted. There were only two substantial fixtures in each of Freestyle, Standard and Renju, not the required three or more. This is limited performance evidence, not a reason to promote the variant or claim playing strength.

| Rule | Nontrivial / 4 | Fixed thread CPU speedup, panel 1 | Panel 2 |
|---|---:|---:|---:|
| Freestyle | 2 | 1.366× | 1.177× |
| Standard | 2 | 1.241× | 1.181× |
| Renju placement | 2 | 1.220× | 1.114× |
| Caro | 4 | 1.317× | 1.173× |

Median of 16 boardwise stock/cache CPU ratios: **1.219× and 1.132×**, equivalent to **18.0% and 11.7%** less CPU time. Rule rows instead use total stock CPU / total cache CPU per rule. A few trivial boards were slower in panel 2. Wall medians 1.219× and 1.122×, descriptive only. Source diff independently reconstructed byte-for-byte from the registered patch; only ray_codes.hpp and search.cpp changed. The rule source and other engine files were identical. Native harness for each tree verified both-color threats against independently rebuilt ray inputs at all cells throughout full place/undo histories, legal/win vectors on final boards, generated candidate fields, fresh static vs incrementally tracked state, and zero restored board/hash. Outcome parity: identical coordinate, depth, score and nodes through every single one of 2,048 measured searches (and the unmeasured prewarm work). Data file includes all positions, including early exits. No per-position timing used to select fixtures.

A separate cold-process 200ms PBrain legality/deadline check returned 32/32 on time; each of 16 pairs chose the same move. Latencies are not fixed-work speed or strength. PBrain median process VmHWM 3368 vs 3496 KiB; native aggregate RSS not a fine-grained cache-size measurement. One pinned CPU (1); no clock/temperature sensors exposed, no frequency or temperature claims; load/UTC available in each block log. Pair-order ABBA then BAAB, board order reversed second panel, fresh TT and child process per arm, untimed prewarm every board. Child process CPU 7.29s excluding compilation. Original experiment is unchanged: 1.147×/1.163×, below its original 1.15× in both panels requirement. No retry.

## Reproducibility
Prerequisites: GNU C++17 on Linux; Python >=3.9; compiled engine/source trees and original 12-board layout accompanying the original frozen axis-cache patch. Source-only delivery; no production change here.

    python3 -B gen.py /path/to/gomoku/tools /path/to/axis-cache/portable/result.json frozen.json
    for m in stock variant; do
      g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -pthread -I/path/to/axis-cache/$m/src bench.cpp /path/to/axis-cache/$m/src/board.cpp -o measure-$m
    done
    taskset -c 1 python3 -B run.py /path/to/axis-cache /path/to/gomoku/tools new-result.json

Original frozen checksums are embedded in run.py; reproducing with different compilers/paths may change executable bytes and is not this registered measurement. Only data export, not repeated runs, is needed to inspect original observations in result.json (records both arms and order, ratio calculations, source hashes, structures and per-position protocol tests). Source files in this folder remain isolated from both candidates. Early attempt before timing stopped at strict GNU unified-diff textual equality, because an identical brace was represented as context vs addition at the neighboring line; replaced it with actual published hunk reconstruction and exact output byte checks. No measurement was performed before this integrity fix.
