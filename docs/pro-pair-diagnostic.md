# Two Pro and two Long Pro full-opening diagnostics

This one-shot profile sends the existing Pro referee through four fixed slots: Pro with the candidate Black then White, followed by Long Pro with the candidate Black then White. The 500 ms nominal/hard limit, CPU 3 shared by both players, one requested thread, no pondering, Rapfi strength 100 and stock Standard NNUE configuration are the same in all four. Warm-up/reset/cleanup have a separate 15 s ceiling. This is not the 20 s acceptance series. A pair is reported per variant with actual colors, never as a combined win rate.

There are no prescribed choices after the required center: both engines receive the entire legal board for White's second move. For Black's third move the candidate confirms its requested Pro mode or the stock Rapfi independently chooses a move in a single masked search. The mask excludes the central 5×5 / 7×7 square. The setup commands and mask are included in the timed request; afterward the runner clears the mask and restores Rapfi's original candidate range. No new opponent binary or synthetic replacement decisions are involved. All later moves are ordinary 15×15 exact-five play.

The sealed manifest names the candidate, official opponent, assets and exact harness by SHA‑256. Its hash must have been published or sent independently **before** the run. Four distinct salted IDs identify the committed slots; these IDs do **not** randomize the opening or imply independent observations. The single per-slot JSONL binds each timed reply to a SHA-256 of the exact ASCII protocol request (reconstructed from the entire chronological board), actor, measured ns and monotonic interval. Appended results report attributable color and exact-five/draw or failure. The separate replay does not call the live rules referee. A partial or invalid game is never credited. The entire plan stops on its first failure; unstarted slots and any unsealed attempt remain visible. Never delete a failed attempt or rerun its slot.

With the fixed manifest and unchanged files in `tools/`, the verification-only command is:

```sh
python3 tools/pro_pair_diagnostic.py audit --evidence PATH_TO_EVIDENCE --scope ORIGINAL_MANIFEST_SHA256
```

This checks fingerprints, schedules, distinct nonoverlapping monotonic intervals, the actual W2/B3 commands, declared resource settings, masked-turn cleanup, legal moves, measured deadlines, terminal outcome and clean exits. It does not cryptographically attest on a third-party server that an executable ran, and a pin to one CPU is not exclusive access to the hardware.

## Recorded outcome: globally stopped on the first fixture

Scope `997d32126a8594584c4b295a93db62e4a4655c0abb22e43dcdc62069daf90e57`. The Pro candidate-Black attempt accepted B1 candidate (7,7), W2 Rapfi (7,6), B3 candidate (7,10). On W4 the runner transmitted the digest of the correct full chronological BOARD and stock Rapfi returned `ERROR Unknown command: 7,7,2` in 1.125 ms. This was **not** a timeout or an engine loss. Both processes exited cleanly. No game reached a terminal position. Slot 2 Pro candidate White and both Long Pro slots remained unstarted; no masked Rapfi B3 was exercised in this series. Do not report any win rates. The receipt and journal are immutable; no retry was made.

Verification independent of the live runner: `python3 analysis/verify_pro_pair_997d3212.py benchmarks/pro-longpro-29a5e9a2-500ms`. Journal SHA-256: `0d1dcf3819078edd64306de8ff5cd24d2a73b8105e943350c066e27c3cdabc54`. Receipt SHA-256: `092f65eed3f599f3643e6624cb6789216be660878110b4ab0b81813a16da6e57`.

The pinned source accepts a fresh BOARD by resetting the position and consuming tokens through DONE (Rapfi/command/gomocup.cpp:603–618, 1302). It also prints its selected move before clearing its asynchronous thinking flag (169–171, 108–110); the input dispatcher discards a command token while that flag is set (1243–1265). A lost BOARD header followed by a coordinate treated as a new command is consistent with the observed error, but the trace does not prove that race was its cause. The fixture must not be resumed or replaced.
