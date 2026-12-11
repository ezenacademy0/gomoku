# Hard offensive continuous-four gate (Standard, 15×15)

Three deterministic synthetic diagrams were fixed **before** asking either executable to move. An independent window-based oracle used a seeded constructive search (154887) for horizontal/vertical elbows, alternating anti-diagonal turns, and mixed-axis turns with a defender straight-three. It enumerates every possible four-making square, requires exactly one forced reply or at least two winning endpoints, rejects a defender immediate win, and rejects overline endpoints. Search through one less attacking turn completed without cutoff; the minimum is **relative to continuous-four forcing attacks**, not to all possible Gomoku winning strategies. Depth excludes the final forced five. The control has two independent opposing immediate wins and no own immediate win. Each position has equal stone counts and Black to play.

**Frozen data SHA-256:** `dea64b6afffee1dd435edfc9bb39d9bf67a0925c45856c1d426f4e41fff6731e`. Each row contains ID, accepted generator attempt, minimum forcing turns (negative for the control), smaller-depth solver nodes at discovery, the 225 row-major cells (0 empty / 1 attacking black / 2 defending white), then zero-based row-major attacking indices for an independently replayed witness. The four boards are the authoritative fixed test inputs. The three positive boards were the first qualifying attempts per family; the negative board is a balanced augmentation of F3 with a double-ended opponent four. Table below presents actual moves, not choices proposed by the fixture oracle.

| Fixture | Minimum attacking turns | Previous 3d14ce1f | Own-VCF 46f8911e |
|---|---:|---|---|
| F1 horizontal/vertical elbow | 4 | Certified root (8,8), but next chose (5,7) without a continuing four | Certified root (8,8); maintained the forced line and chose a winning finish |
| F2 alternating anti-diagonal | 5 | (3,6) has no VCF within seven attacks | (10,5) starts an independently verified win; engine maintained all five attacks |
| F3 mixed axes / counterthreat | 6 | Certified (8,8) and maintained the attack | Certified (8,8) and maintained the attack |
| C1 opposing immediate wins | — | Cannot prevent both wins | Cannot prevent both wins |

Both binaries received ordinary `INFO rule 1` / `INFO timeout_turn 150` / `BOARD` commands with equal warm-up. Each actual root was classified independently to depth seven. Every positive witness was replayed with a separate straight-ray implementation from the original board; certificate validation explicitly checks that the opponent has no winning counter-move. When an actual engine line creates multiple final winning endpoints, the script asks the engine for a real final winning reply after **each** endpoint is blocked. A non-blocking move necessarily leaves an existing winning point untouched under Standard. A quiet move or missing VCF is not evidence of losing the game by other means.

The three attacks yield 2/3 → 3/3 certified actual roots and 1/3 → 3/3 sustained forced lines, plus a negative control. This is a small, constructed tactical regression gate: **zero matches played, no win-rate or Elo inference**. Absolute root elapsed times in the JSON are descriptive only.

## Reproduce

From this directory, preserving the repository's `tests/offensive_vcf_protocol.py` helper:

```sh
c++ -O3 -std=c++17 hard_oracle.cpp -o hard-oracle
python3 hard_verify.py
python3 hard_compare.py /path/to/previous-engine /path/to/new-engine
```

`hard_verify.py` replays every positive witness and exhausts **every legal first move** at one less turn independently of either engine. Re-running the unmodified oracle with no arguments regenerates the three positive fixture lines (subject to its discovery time/attempt cap), but reproducing the verification does not require generation. See `hard-comparison.json` for all selected coordinates, independent witnesses, actual repeated engine moves, endpoint replies and two binary hashes.
