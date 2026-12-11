# 4–9-worker feasibility: correctness-only, not a speed/strength result

**Review candidate only; production stays unchanged.** Repo core snapshot 5e2032aa, stock PBrain SHA256 `08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259`; isolated candidate `d9a0b68b6b0bc1f2ed377806e17c5267dcbceb75f457d0a3c86cde5bdf65d78e`. The current cloud hides cgroup capacity, so this proposal intentionally does **not** let a production request use more than three here. No 9-core timing, no games, no new qualifications. A larger team is a request, not a statement that it is fastest or better than three.

## Behavior and limits

- Same default of one and same 1–3 admission behavior. Only explicit integer requests 4–9 on ordinary 15×15 Standard may attempt a wider team. Other modes, Pro/Long Pro/Swap2 sessions, and short turns retain their existing gates. An invalid token still resets to one; >9 remains bounded by the legacy limit rather than silently enabling a larger team. Existing terminal, legal moves and tactical guard paths run first.
- At least 1,000ms **effective budget**, not just advertised timeout; at least 500ms must remain at split time for wider admission. Limit by request, sched_getaffinity count, conservative floor of visible quota, and headroom. Because the prior principal move is searched serially, wait for at least two *remaining* root candidates per worker: max 4/6/9 requires at least 9/13/19 legal candidates. There are at most 24 candidates. Low fanout or dwindling time falls back to legacy-sized split, or fewer if the number of roots is smaller. Time gate applies at split admission, not as a predictor of exactly how many threads will run on every iteration.
- Additional Linux glibc ≥2.18 path resolves a full visible cgroup-v2 mount, takes the minimum CPU bandwidth and remaining bytes across visible parent/child layers, and distinguishes explicit `max` from unknown. A real root may lack nonroot `cpu.max`/`memory.max`; only accept that when its controllers are present and a nonroot level was verified. Unknown, malformed, escaped, partially readable or unsupported layouts (including v1-only resource discovery for the extension) do not raise the legacy cap. A namespace or changing shared resources may still hide other limits. [Kernel cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- Physical budget is the minimum of `MemAvailable` and visible cgroup headroom; virtual address budget is **soft RLIMIT_AS less current VmSize**, or explicitly unlimited. Obtain actual glibc default pthread stack/guard. Reserve a fixed 32MiB margin (includes the shared candidate-root TT and setup), plus full stack/guard +2MiB physical and stack/guard +66MiB virtual per extra worker (includes a conservative potential allocator arena). Known low limits can lower the requested wide team. This is an admission estimate, not reserved RAM or a guarantee against OOM; limits may change after the sample. No memory/CPU settings are modified. An operator's separate cap or visible host RAM alone does not prove hidden parent CPU capacity.
- `YXSEARCHPROFILE ... team_limit=N` remains a **potential upper bound**, not observed utilization: exact work count, tactical guards, single-root constraints, later memory/clock changes, or thread creation failure can reduce actual helpers. No new engine strength/competition evidence is represented by that value.

## Observed results

1. **35** deterministic resource/work controls including 4/6/9 positive synthetic capacities, fractional and nested quotas, malformed/missing files, v2-root detection, low/current memory, RLIMIT budget model, invalid stack, affinity, low time, root fanout and non-wide requests.
2. Current actual runner: affinity 2,7,8 (secondary 2 only), cgroup CPU and memory files unavailable, proc MemAvailable ~9.4GB, glibc default stack+guard 8,392,704 bytes. A live process under 128/256/1024MiB AS limits reported correspondingly smaller virtual headroom; it did not infer a 9-CPU allowance from that or from host memory. **32 end-to-end profile cases** (16 per affinity) matched stock on this constrained host: default, 2/3/4/6/9/999, malformed/overflow/negative, short remaining turn or time, Renju, Pro, post-Swap2 and explicit deep mode. Max reported public team: 3 on 2,7,8, or 1 on CPU2.
3. **Correctness-only forced logical teams**: for two independently specified published positions, depths 2 and 3, manually feed a logical 4,6,9 workers into the opt-in splitter while the whole process was confined to the three approved CPUs. For all 12 combinations, both full-window and scout root vectors, nodes, scores and selected moves matched serial evaluations of **the same fixed-membership search**, not an exhaustive game solver. Three tied maxima exercised stable order. Test-only interposer counted 321 successfully launched helper threads across iterations including the failure test; injected three EAGAIN creation failures and the remaining worker(s) drained the queue with unchanged result. Every call ended with one process task. No assertion of nine physical CPUs or speedup.
4. No scaling evidence that nine should be a recommended default or used in a rated trial; the principal root is serial, siblings have unequal workloads, there are ≤23 siblings, and thread creation/join recurs at each depth. An independently approved exclusive test on a host with observable CPU/memory and at least 9 eligible CPUs would be needed to measure scaling. Until then the proposal is experimental.

## Isolated reproduction

D = this package; R = frozen checkout; run in an expendable copy. For profiles ensure the listed CPU IDs are available; never expand an assigned cpuset. Rerunning this here was limited to CPUs 2,7,8.

```sh
git apply "$D/wide_team.patch"
make
g++ -Isrc -O2 -std=c++17 -pthread "$D/admission_test.cpp" -o admission_test
./admission_test "$(mktemp -d)"
g++ -Isrc -O2 -std=c++17 -pthread "$D/system_probe.cpp" -o system_probe
g++ -std=c++17 -shared -fPIC "$D/counter.cpp" -ldl -pthread -o counter.so
g++ -Isrc -O3 -std=c++17 -pthread "$D/semantic.cpp" src/board.cpp -ldl -o semantic
LD_PRELOAD="$PWD/counter.so" taskset -c 2,7,8 ./semantic
taskset -c 2,7,8 python3 "$D/public.py" build/pbrain-gomoku "$STOCK" ./system_probe
taskset -c 2 python3 "$D/public.py" build/pbrain-gomoku "$STOCK" ./system_probe
```

The private forced-team fixture and interposer are solely for correctness testing; neither is compiled into the shipping candidate. This patch is separate from the incremental pattern cache and from any candidate engine in an ongoing official series.
