# Synthetic Standard exact-five tactical holdout, v1

These are **move classifications**, not game results. The fixture file is
immutable (SHA-256
`6ced437e0755dd96c31ba10af697a36cae53496d5b210655dad9e27e0a280094`).
Fixture IDs and expected classifications were frozen **before** asking for
the new candidate executable or seeing any candidate outputs. No move was chosen
because an engine happened to succeed or fail. The eight base families were
constructed from geometric patterns, not plies from the historical tournament.
The test checks every full fixture against prefixes of the eight complete
archived games, including all square symmetries, color inversion and translation.

**17 boards, eight families.** We include a rotated copy of each base, and one
translated white-to-play version with a distant stone to maintain turn parity.
These are dependent controls. Seven boards across three base families contain
a provably losing forcing-four probe. The other ten boards consist of five
control families. In particular, some negative controls mean that a **specific
certificate fails**, *not* that the probe is a good strategy.

| Base ID | Independent expected condition |
|---|---|
| P01 | Opponent's mandatory block makes crossing open threes; each of 213 legal replies has a verified continuous-four loss within the bound. |
| P02 | Filling a broken four creates a vertical winning fork for the opponent; all 217 replies lose. |
| P03 | Edge/diagonal decoy four creates a horizontal winning fork; all 217 replies lose. |
| N01 | Two distant guards turn apparent winning completions into overlines. The mandatory block does not prove universal loss within the bound. |
| N02 | Candidate's probe **wins** by creating multiple distinct exact-five threats; the opponent has no immediate win. |
| N03 | The apparent fourth stone threatens only an overline; it is not a forcing four under Standard. |
| N04 | Ordinary fourth stone with a real reply and a counterthreat, but 4 of 217 continuations evade the bounded certificate. |
| N05 | Defender already has an immediate winning move and is not obliged to parry a four. |

**Method.** Geometry-only window search generates continuous-four certificates
of at most three attacker turns after the opponent's mandatory block. A separate
ray enumerator reconstructs each witness, including independent exact-five
checks at both ends and immediate defender counterwins. All legal candidate
replies after a forced block are considered. No search engine is invoked by
the label checker; no full minimax value is inferred from a negative result.

```sh
python3 tests/test_standard_synthetic.py
python3 tools/verify_standard_synthetic.py > /tmp/oracle.json
cmp /tmp/oracle.json analysis/standard_synthetic_oracle_v1.json
# Optional isolated PBrain probe: START 15 / INFO rule 1 / 200 ms / BOARD / DONE.
# This starts a fresh process per diagram; it does not play any matches.
python3 tools/verify_standard_synthetic.py --engine /path/to/pbrain > /tmp/moves.json
```

**Interpreting candidate output.** For each diagram the optional diagnostic
records the engine move, whether it equals the preselected probe, how the same
oracle classifies that actual move, and whether an immediate bounded VCF
against the returned move is proved. Avoiding a named bait alone does **not**
prove the selected alternative is safe. On negative controls there is no
requirement to choose one particular move; for N02 credit any independently
verified winning fork, not only the preselected one. There are no pass/fail
thresholds, win-rate estimates, or evidence about a 20-second match here.
