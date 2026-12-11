# Pro and Long Pro: one-game referee

Use `tools/pro_match.py` on Linux with the project candidate that supports
`YXOPENINGINFO`, the same-version `tools/match.py` and `tools/pro_opening.py`,
and the unmodified pinned AVX512-VNNI [Rapfi release bundle](rapfi.md).
Use an AVX512-VNNI-capable machine. The program verifies the binary, config and
relevant weight digests, then requires the standard NNUE load message. Run from
the project root, with both executable paths set:

```sh
python3 tools/pro_match.py --candidate "$CANDIDATE" --rapfi "$RAPFI" \
  --variant pro --candidate-color black --turn-ms 20000 --threads 1 \
  --out pro-black-01.jsonl
```

`--variant long-pro` selects the other opening. Each command plays **one** game,
not a series; an existing output path is refused. Nonzero exit / incomplete
status means the result cannot enter the win count. JSONL streams ordered moves
as played. The nominal limit equals the hard wall deadline for a normal turn.
Preflight/cleanup have separate, recorded deadlines: identical neutral warm-up,
per-game process reset, and unscored opponent mask cleanup. The runner logs
binary and bundle fingerprints, host platform, process affinity, requested
threads and per-move wall times. One test does not certify overall hardware
parity, actual use of the requested threads, or a 9/10 win rate. For a serious
series, predeclare symmetric CPU and memory allocations, opponent settings,
engine snapshot, color schedule, and failure policy.

Ruleset here: 15×15; black's B1 must be center (7,7), W2 may be any unoccupied
intersection, B3 must have Chebyshev distance at least 3 (Pro) or 4 (Long Pro)
from center; then exact-five for either color. Engine colors are fixed, no
swaps. This is an explicitly specified variant, not an assertion about similarly
named variants. Both engines are actually asked for every move; out-of-rule
choices are not silently replaced or credited as wins.

For candidate turns, the project-only `INFO opening pro` / `longpro` selects
the opening, then `YXOPENINGINFO` must confirm the selected mode before play.
For Rapfi B3 only the referee sends `INFO caution_factor 5` (full-board
candidate range) and prohibits the central 5×5 / 7×7 with `YXBLOCK`; Rapfi
selects its own move from the remaining roots in one search. Mask setup is
inside that turn's wall clock. Cleanup always attempts `YXBLOCKRESET` then
`INFO caution_factor 3` (release default `square3_line4`), then `ABOUT` as a
barrier; if state cannot be restored the game ends incomplete and both processes
are discarded. A fresh process per game prevents any mask leaking into later
games. For the native engine-only evidence see [the isolated probe](pro-mask-probe.md).


### Integration check (not an outcome)

Using candidate SHA-256 `c48c325c0670ca51bdc260c0b952bbbc4b64111f59594afaede3970cf28024c3` and the pinned AVX512-VNNI opponent, two deliberately **three-ply-only** probes ran with a 500 ms hard turn limit and one requested thread. Both passed candidate opening-mode and opponent NNUE checks. In Pro, the candidate chose B1 (7,7), Rapfi chose W2 (7,6), and the candidate chose B3 (7,10). In Long Pro, Rapfi chose B1 (7,7), the candidate chose W2 (7,6), and masked Rapfi chose B3 (6,3); the cleanup barrier confirmed restoration. Neither game continued to a result. The tests cover the rest of the game against scripted engines, not as evidence of strength against Rapfi.
