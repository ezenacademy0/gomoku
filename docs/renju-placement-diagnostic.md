# Ordinary Renju placement diagnostic (not an opening tournament)

This two-game 500 ms/turn screen is **not** a 20-second acceptance trial,
official championship or advanced-opening match. Start with a truly empty
15×15 board; actual Black receives BEGIN and must play (7,7). Reject a wrong
first move, never substitute the center. Candidate is Black in game 1, White
in game 2; thus the required first move is identical, no other moves are forced.
No passes, draws by full board only, and automatic referee adjudication.

The host implements the basic middle-first rule and board results in
[RIF rules §§4.2 and 9.1–9.3](https://www.renju.net/rifrules/). White wins with
five or more; Black wins with an exact five, which takes precedence over a
simultaneous foul. Otherwise a genuine played Black overline, double-four
or forbidden double-three ends the board in a White win. Both the offending
coordinate and its independent classification must survive replay. A malformed
coordinate, off-center start, protocol error, time limit or missing NNUE
evidence is **not** a White win or a forfeit: stop without scoring that fixture.

Assigned colors and free subsequent placement do not reproduce the RIF
triplet, swap or fifth offers in §§11–12, Yamaguchi, Soosõrv, Taraguchi,
or [Gomocup's expert openings and 200-ply draw](https://gomocup.org/detail-information/).
Nor does this diagnostic implement RIF passing or human clock/claim procedures.
The independent host-side recursive referee is tested, not officially certified.

The run pins the [official Rapfi release](rapfi.md), executable, source revision
of the local runner/referee and every referenced config/model file by SHA-256.
Before scored play in each game it requires observable configuration/evaluator,
both Renju black/white NNUE load messages, and a cleared transposition table.
A hash by itself is not a load test. Both engines get the same unrelated tactical
warm-up, separate 15s setup deadlines and RESTART; only Rapfi receives its
documented silent hash-clear. Both are pinned to the selected logical CPU
on a shared Linux host and sent one-thread/no-ponder options; Rapfi strength
is 100. The setup is not part of either scored game. Each live move has the
same hard 500 ms wall deadline, with no extension. No retries, alternates,
or resumed states: a missing receipt leaves the scope undecided. Keep the
evidence even if the first game failed.

    # Stage ONLY after the exact candidate SHA and asset directory are approved.
    python3 -B tools/renju_placement_diagnostic.py stage --state NEW_STATE \
      --candidate CANDIDATE --candidate-sha CANDIDATE_SHA --rapfi-dir VERIFIED_DIST --cpu CPU
    # Save the printed scope digest independently before play.
    python3 -B tools/renju_placement_diagnostic.py run --state NEW_STATE --scope SCOPE_SHA
    python3 -B tools/renju_placement_diagnostic.py audit --evidence NEW_STATE/evidence --scope SCOPE_SHA

Share the evidence directory and independent scope/receipt SHA, not the private
binaries or configuration. The evidence includes logical protocol requests
and replies, timed coordinates, warmed neural proof, terminal/foul classification,
engine exit codes and per-game hashes. Its checks prove consistency, not a
cryptographically authenticated remote execution. Replay needs the four pinned
files: this runner, development_ladder.py, match.py, renju_referee.py.

    python3 -B tests/test_renju_placement_diagnostic.py -v
    python3 -B tests/test_renju_referee.py -v

Test harnesses inject inert model files and fabricated local engines in-process;
the real CLI has no option to override the official resource hashes.

Completed scope: [sealed receipt](../benchmarks/ordinary-renju-29a5e9a2-500ms/receipt.json). Both sides played the opening themselves. All 81 moves met the hard 500ms bound; match maxima were 476.906ms and 482.391ms (rounded up). Independently replay: 

```sh
python3 -B tools/renju_placement_diagnostic.py audit --evidence benchmarks/ordinary-renju-29a5e9a2-500ms --scope 761782e6c5a4b1a35b00e476e8a8400156278ea0aab67c4db0414e9873a0d398
```
