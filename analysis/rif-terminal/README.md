# Can stock Rapfi help White choose between two offered Black fifth stones?

**One narrow terminal decision worked; native RIF opening support was not established.** In a fixed 15×15 four-stone position, unmodified Rapfi 250615 searched exactly two independently validated, non-equivalent legal B5 alternatives. An external policy acting for White used the lower of the two searched Black scores. A second actual Rapfi search from the resulting board then made White's sixth move. No match, win, opponent-strength or Renju qualification result follows.

**Position.** Fixed ordinary RIF triplet (7,7), (7,8), (8,7); the scripted second participant swapped, so A was White and B Black. Fixed White fourth (6,6). B's **fixture**, not an engine-generated offer, was {(8,6),(9,8)}. The search outputs are zero-based coordinates and internal units, not probabilities:

| Queried B5 root | Root depth | Selective depth | Reported nodes | Black score | Reported line |
|---|---:|---:|---:|---:|---|
| (8,6) | 3 | 4 | 6 | +247 | (8,6) (6,8) (6,7) |
| (9,8) | 3 | 4 | 8 | +201 | (9,8) (6,7) (8,9) |

The engine itself, acting as Black, returned (8,6). White's external policy correctly selected **Black's (9,8)** instead. The unused (8,6) then became **White's actual unmasked sixth move**, not the anticipated (6,7) from that root's first line. The W6 search (root depth 3, selective depth 6) scored −459 from **White's** perspective, +459 from Black's. Root scores of independent searches with different plies/positions are not a calibrated win rate. Equal root depth does not imply equal nodes: **6 vs 8; a requirement of strictly equal per-alternative work was not met.**

**Fixed controls.** Official release and assets match the [existing opponent pins](../../docs/rapfi.md). One process, strength setting 100, one thread, no pondering, CPU 2; independent exact-five/Renju legality checks and opening-role state transitions. The diagnostic deliberately capped *both* phases at depth 3. An unrelated tactical warmup, both Renju NNUE load confirmations, initial hash clear and synchronization were setup-only. The entire actual choice, root-mask construction/transmission, restoration of default candidate range and hash clear, W6 search and checked transition shared one hard **500 ms** stopwatch (22.629 ms observed). Clean exit 0 confirmed. No retries. Affinity and elapsed time are host observations, not independently attested measurements.

**Protocol findings.** [YXBOARD and board loading](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L602-L671) accepts our alternating, chronological relative-color labels without passes. [YXBLOCK and YXNBEST](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L674-L714) restrict the first search to the two roots. The [multi-PV loop](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/ab/search.cpp#L275-L307) and [detailed output](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchoutput.cpp#L95-L132) provide per-root score and raw-coordinate line, unlike a static evaluation or lone final coordinate. The parser requires a complete, distinguishable pair at one finished depth, accurate raw root identities, unique coverage, legal continuations, and agreement with the strongest Black coordinate. Unknown/mate-wildcard scores, ties, missing/unequal completed depths and interrupted responses do not produce a ranking. [Sending the result also updates the board](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L103-L113); it is essential to clear the entire root mask, restore range, clear TT, and discard that temporary board before submitting the actual five stones. The unused offer is not an obstacle or stone.

**Offline reproduction** (example directory: `analysis/rif-terminal/`; no external executable is launched):
```sh
d=analysis/rif-terminal
python3 -B "$d/test_rif_terminal.py"
python3 -B "$d/test_replay_rif.py"
python3 -B "$d/replay_rif_terminal.py" "$d/official-once.json"
```
The trace SHA-256 is `4bc003b4d03a2e97c234af169caa18e1ff2f21eda6a4d51cdc966ee77accd7fa`. Eight tests cover role inversion, POV, scores/mate ordering, duplicate/equivalent roots, bad lines, ties, incomplete depths, nonzero exit, timeout, incomplete sets, bad mask, stale board and wrong returned coordinates. This is one supplied position and one assisted participant's terminal choice; it does **not** choose an opening triplet, model swap/offer negotiation, or demonstrate a search policy for both participants.
