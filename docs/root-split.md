# Experimental ordinary Standard root splitting

**Decision:** suitable for review as a Linux opt-in, not evidence of improved
playing strength. No matches, rating, Renju/advanced results, or 20-second
acceptance runs. The old INFO parser silently ignored thread_num while the
historical Rapfi manager requested nine threads; actual utilization in that
old trial wasn't measured. Ordinary installation/absent INFO stays sequential.
The prototype enables only 15×15 plain Standard, explicitly requested ≥2
threads, external timeout and remaining time both ≥200 ms, and an effective
search budget ≥175 ms. Explicit Pro/Long Pro/Swap2 and all other board rules
stay on the original sequential path. A successful Swap2 session stays
excluded after forced-color BOARD until restart. Bad thread_num resets to one.

**Implementation.** A shared monotonic deadline begins before resource discovery.
Before any split, keep the native immediate-mate, mandatory-reply, legal-root
and own-VCF/defensive certificate paths. After the gates, select the existing
root candidates. At each iterative depth evaluate the previous best root first
with a full window. All siblings scout against its fixed incumbent; re-search
a strict fail-high before it can win the iteration. A fail-low stores only
an upper bound equal to the incumbent; **that is not an exact score**. Stable
root order resolves ties, not completion order. Private worker boards, ray state,
and hashes; workers exclusively borrow the candidate root's 4096-entry TT
slice across iterative depths. No sharing of mutable TT entries. Worker count
does not change the TT allocation. Subtree selective membership is fixed before
TT-based ordering. It is a selective search, not exhaustive game-tree minimax.
All workers join; a partial iteration returns the previous completed choice,
or the pre-vetted fallback if none completed. Resource exhaustion falls back
conservatively. All materials derive from this repository or original work.

Resource policy: bounded by caller, actual sched_getaffinity, conservatively
floored visible ancestor Linux cgroup v1/v2 quota, and at most **three native
threads total including the caller**. Non-Linux/unknown affinity defaults to
one; an absent quota hierarchy is reported unknown, not interpreted as dedicated
hardware. On this host: 9 CPUs visible overall, taskset to 4,5,6 throughout
compilation and search; CPU3 unused. The environment hides cgroup quota files.
CPU time is shared; scheduling jitter matters. This is not hard realtime.

## Evidence

- Two independent clocked passes on four fixed synthetic nonterminal diagrams,
  each at 200ms and 600ms, two repetitions per configuration, alternating
  order. Includes fast proof positions and ones that actually exhaust time.
- In each pass: 15 fixed-depth diagram/depth comparisons (depth 3–5, five
  diagrams), same exact actions/scores as a serial full-window oracle. The
  production-equivalent one-, two- and three-worker scout policies had identical
  root bounds, nodes and stable selections; each alleged improvement was exact
  and every fail-low truly no better than the head; five tied-maximum cases.
  These fixed-depth comparisons intentionally disable the two clock-sliced root
  proof probes to isolate the search layer; timed and forced-guard runs keep them.
  At fixed depth 5, first pass summed 62.849 ms (one) vs 41.950 ms (three);
  second 64.755 vs 39.199. Two-worker results 40.201 and 44.655: three was
  not always fastest. The unoptimized all-full-window v1 speedup of 2.18× was
  *not* the production-equivalent baseline and must not replace these figures.
- In both clocked passes vs stock: at 200 ms three workers finished 1 extra ply
  on two calls and 2 extra plies on two; four ties. At 600 ms gained one ply
  on two calls, tied six. 0 depth regressions; **all 32 selected moves matched
  stock**. Aggregate time on the eight 600ms calls 2.088→1.133s, confirmation
  2.129→1.248s (some stop on mate or depth cap); don't report this as an Elo
  estimate. No scored move-rate or evidence at nine threads.
- Process-specific Linux VmHWM: stock about 3596 KiB and 3-worker 4364–4404
  KiB. Linux getrusage can retain the parent's pre-exec high-water mark; use
  proc_hwm_kib from these logs. Each probe returned to a single task after join.
- Independently replayed 64 existing D4/color/rule offensive certificates and
  verified 16 native root selections (Standard threaded, Freestyle unchanged);
  additional mandatory reply, overline/expiry and allocation/affinity guards.
- The first unguarded 54-request tiny-clock native probe had **two** overruns:
  20ms stock at 26.109ms; 50ms/multi at 54.649ms. Therefore don't enable the
  split below 200ms, and don't claim stock or Linux is a hard real-time system.
  The gated public-protocol run of 90 diagrams had no overshoot; final binary
  with cap=3 additionally passed 60 explicit protocol requests at 200/600ms,
  including two nontrivial wall-consuming boards and requests for 999 workers.
  Only synthetic single BOARD requests. All raw observations retained.

## Recheck

Compile with C++17, -O3 and -pthread. From the repository root:

    g++ -Isrc -O3 -std=c++17 -pthread analysis/root-split/root_probe.cpp src/search.cpp src/board.cpp -o probe
    taskset -c 4-6 python3 -B analysis/root-split/compare_scout.py ./probe NEW.json
    g++ -Isrc -O3 -std=c++17 -pthread src/main.cpp src/search.cpp src/board.cpp -o pbrain
    taskset -c 4-6 python3 -B analysis/root-split/protocol_probe.py ./pbrain NEW-protocol.json 200,600
    g++ -Isrc -O3 -std=c++17 -pthread tests/threaded_vcf_guards.cpp src/search.cpp src/board.cpp -o guards
    taskset -c 4-6 ./guards

The benchmark protocol script runs diagrams, not self-play. Keep the three
raw generations: original unguarded tiny clocks, first gated sample, final
capped stress sample. The two scout JSON records contain move, wall, bound,
depth, node, memory and thread data per trial. The provided source diff is
relative to search.cpp SHA 73a9d559… and main.cpp SHA e29fc0a1…. Re-review
instead of applying blindly if other contributors changed these files.

[scout-v2 full per-trial JSON (gzip)](../analysis/root-split/scout-v2.json.gz), uncompressed SHA-256 `9acda812837837cb50ceda697ad53a4514fa91aea04a144a9f50009f576001e8`.

[scout-v2-confirmation full per-trial JSON (gzip)](../analysis/root-split/scout-v2-confirmation.json.gz), uncompressed SHA-256 `60255095e6854417aaa90e31f12aa9fd47c2ff5177d2efc6844be5fe0c49aedb`.
