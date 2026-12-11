# Optional long-turn profile (ordinary Standard)
`INFO deep_search 1` enables up to 16 iterative depths instead of 10, only in
ordinary 15×15 Standard after reserving at least 2,000ms of internal move budget
(so both the advertised turn limit and remaining match time must be at least
2,050ms). `INFO deep_search 0` restores the original cap. Default is off. Unknown
or malformed values (including missing/extra arguments) disable the option and
do not produce a protocol response. Like other INFO settings, the configuration
persists across START/RESTART; write 0 to disable in a reused engine process.
The option never obliges the engine to reach 16. It does not change clock
reserves, immediate wins, forced blocks, tactical proofs, mate cutoffs, beam
width, evaluation, or default thread count. With a separately requested
`INFO thread_num N`, the existing resource-limited team may use the same
ceiling. Renju, Caro, Freestyle, Pro, LongPro, Swap2 negotiation and placements
after an observed Swap2 negotiation keep the original limit. If an external
manager silently starts from a board after a swap without declaring it,
the ordinary Standard engine has no way to identify the preceding negotiation.

A repeatable benchmark should explicitly set `INFO rule 1`, `INFO deep_search 1`,
`INFO timeout_turn 20000` and document its thread/resource setting, engine hash
and clocks. Never relabel historical scores as this new profile. A four-position
serial 20-second diagnostic reached depths 12–15 instead of 10 while returning
the same four moves: budget usage was established, not stronger play.

After START and your INFO settings, send the optional read-only `YXSEARCHPROFILE`.
On a supported initialized board the exact single line format is
`SEARCH_PROFILE v1 deep_search=1 ceiling=16 thread_num=3 team_limit=3` (example).
Here `deep_search` and `thread_num` are requested settings. `ceiling` and
`team_limit` reflect current rule/size/opening/clock and visible CPU constraints;
the latter is a permitted upper bound, not a promise that workers were spawned
or that any given depth was reached. Query again after changing settings or
clock. An uninitialized/incompatible context or query argument returns ERROR.
A referee requiring this profile must treat UNKNOWN, missing or mismatching
readback as unsupported, not as permission to continue.

A [separately frozen exact-W/D/L check](../analysis/depth-profile/heldout-endgame/README.md) found two valid late-game positions. Both profiles chose the unique winning move on both. Two harder 13/14-empty strata produced no eligible board; no substitutions or win-rate inference.

## Reproducing the two binary identities

The [public integrated source](https://github.com/ezenacademy0/gomoku/tree/5e2032aa5efbb8ef045dcc6f328a2ca455427f58) includes both long-turn search and the Swap2 five-stone role fix. On the recorded Debian GCC 14.2 x86-64 toolchain, the normal `make` flags produce SHA-256 `08b0e60ff6d64ad0563c8591865109be678831afdd5c4c0c103636704e4c0259`. Do not expect byte-identical executables across different compilers, platforms, or flags.

For the exact pre-merge binary used by the frozen endgame study, **use a separate empty scratch directory**. Set `ROOT` to a checkout of the public commit linked above; this sequence never edits that checkout. The trial engine differs only by omitting the Swap2 fix. This reconstruction was build-tested, not inferred from filenames.

```sh
cp -R "$ROOT/src" ./src
mkdir tests
cp "$ROOT/tests/test_swap2_permutation.py" tests/
git apply -R "$ROOT/analysis/swap2-consistency/swap2-minimal.patch"
g++ -Isrc -O3 -std=c++17 -Wall -Wextra -Wpedantic -pthread src/main.cpp src/search.cpp src/board.cpp -o pbrain-gomoku
sha256sum pbrain-gomoku
```

Reproduced study binary: `bcf3b8d8c8ee8673cfc246bece4fa9b1e33d8b8aad4a273571975dccc3fd799a`. The historical trial and the merged binary both selected the same two verified winning moves under both caps in a post-merge check; the latter is an integration regression, not new blind data or a competition.
