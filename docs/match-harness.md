# Match evidence, not an assumption of strength

On Linux/macOS run the native executable and an independently obtained Rapfi binary.
The bundled tool has no Python dependencies, never invokes a shell and refuses to
overwrite a result. Supply fresh output names. An actual game, not a warm-up or
tactical fixture, must be replayable from its log.

```sh
python3 tools/match.py run --candidate ./build/pbrain-gomoku \
  --opponent /absolute/path/to/pbrain-rapfi --opponent-cwd /absolute/path/to/rapfi-distribution \
  --rule standard --games 10 --turn-ms 20000 --opponent-info 'strength 100' \
  --opponent-info 'thread_num 1' --opponent-info 'pondering 0' \
  --opponent-hashclear --out standard-run.jsonl
python3 tools/match.py audit standard-run.jsonl
```

The example uses one Rapfi thread for portability: **not a claim about strongest
hardware or configuration**. Pin both executables, release/config/model files,
CPU/time/memory limits and number of threads. Save their hashes along with each
run. Use a fresh candidate executable snapshot and no other heavy jobs during a
scored series. Use a small turn budget and fewer games for diagnostics; the
audit labels those scores ineligible. Setting Rapfi's strength option is not by
itself proof that the weights loaded or that this is the latest release.
See the [protocol](https://plastovicka.github.io/protocl2en.htm) and
[Gomocup rules](https://gomocup.org/detail-information/).

15x15, five distinct predeclared opening positions, each played twice with colors
reversed. These are basic paired development openings, not a claim of theoretical
balance, hidden holdout testing, or universal playing strength. A full run plays
all ten; no credible rate is inferred from ten games. Black starts and all initial
stones are placed before play. This is **not** a simulation of choosing colors
or negotiating opening moves. A fresh process for each side and game receives
the same unscored, unrelated tactical warm-up (setup deadline), then RESTART;
Rapfi may additionally clear its hash with YXHASHCLEAR. Wall time for a scored
move includes sending BEGIN/BOARD/TURN and receiving a full coordinate line.
No extensions, grace-time, emergency moves, or background pondering.

The runner saves one manifest/summary log and a flushed journal per game. Each
record includes the predeclared opening, candidate color, moves, elapsed
nanoseconds and terminal reason. Game completion is determined **independently**
of the engines' claims. In Standard, five exactly on any axis wins even when a
different axis has an overline; Freestyle accepts five or more. Draws require a
full board without a winner. Illegal responses, timeouts and process/configuration
failures are unscored errors, not free wins. The audit replays moves and checks
pairing, elapsed times and claimed results; a 9/10 score reports only that
sampling condition, not an authenticated opponent or project-wide success.
OPENINGS and the referee implementation are part of the benchmark version;
archive their hashes with published results.

Two further modes are supported with additional independent verification.
`--rule renju` adds black foul/white overline adjudication before each move; it
is Renju **placement** play and does not stand in for RIF, Yamaguchi, Soosõrv,
or Taraguchi opening selection. `--rule swap2` uses actual decision-making by
both agents (provisional first seat alternates), then Standard placement.
It records and replays each actor's negotiation, wall time and final stone color.
If ten negotiated games do not give five actual games of each color, the strict
acceptance audit marks the batch ineligible: do not cherry-pick completed
games to force an agreeable score. Other opening-rule names are not aliases.
