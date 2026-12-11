# Off-board quiet-attack detector (15×15 Standard only)

Can an enemy move that makes **no four yet** already win? After a proposed root defense, this experiment proposes at most 12 opponent setup squares where two or more axes have pair support. If the position calls for an immediate win or block, the quiet detector does not claim it. For each proposed genuinely quiet move it enumerates **all** legal defender replies, including distant and immediate counterwins. Every reply must admit a replayable exact-five continuous-four certificate (up to seven attacker turns including the final five). Positive coverage is replayed in Python by independent geometric rays, checking exact endpoints, defender counterwins, and total coverage. Timeout, incomplete coverage or any unknown reply means *unproved*, never draw or proof of safety.

The test positions were chosen before running the prototype: the quiet intersection [8,6], its rotated image, already occupying the intersection, an immediate defender counterwin and an overline guard case. At each of 100, 200 and 500 ms, both positives produced 215/215 checked branches (about 0.34–0.38 ms in the recorded detector run); the three negative controls correctly did not produce a proof. These are independent checks but not 15 different positions. The stopped [8,6] control is not a proof that the whole board is safe.

Across all 41 actual candidate decisions in the [two completed pilot games](../standard_v3_fresh_audit.md), the single-setup prototype produced three positive covers at 100 ms. G2 W16 permits quiet B [8,3], which was not the played B [8,8], and all 208 white moves admit a checked line. The first direct-refutation-only loss in this game is W18, two plies later. G1 B55/B57 both permit quiet W [3,10]. None establishes a saved game: the offline oracle already proves that every move is lost at those positions. The G1 B47 and G2 W12 earlier positive proofs require multiple tactical layers. The frontier ranking can miss a quiet setup; a positive-only checker is not a general move selector. This code is not integrated in the playing engine.

From repository root (standard C++17/Python 3, no external programs besides compiler):
```sh
c++ -O3 -std=c++17 -Isrc analysis/quiet-vct/probe.cpp src/board.cpp -o /tmp/quiet-probe
python3 analysis/quiet-vct/verify_quiet.py /tmp/quiet-probe > /tmp/quiet-report.json
```
The report contains coverage hashes and observed timing. Wall-clock timings are not repeatable bit-for-bit. A slow machine may return unknown at its deadline. No matches or benchmark wins are counted by these tests.

Follow-up: on [four frozen quiet-trap cases plus one immediate-win control](../quiet-decision/holdout.json), both already published engine builds selected the same non-refuted move on every case. The planted distractor lost to a quiet setup on all four. The [actual outputs](../quiet-decision/baseline.json) show no evidence to turn this experimental detector on in production; it is kept as off-board analysis only.
