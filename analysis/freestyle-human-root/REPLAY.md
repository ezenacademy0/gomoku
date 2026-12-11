Research patch only; do not apply to a live/canonical engine. Against an isolated
copy of src from [public commit 08c9c37](https://github.com/ezenacademy0/gomoku/tree/08c9c37fbeb4f3ad39b5c8d5764872b163990043/src), with SHA256 search.cpp
1e7425429470b3f27bbdf652ea904a50d499e7b9f49474e86ff215525c5135e1, main.cpp
b4381d879d84633efc79cf08ff43713afe1f70d134d1a2d8668f0830ee10d727 and board.cpp
60c5f703b2e498f7747a080ee5fc164ab784c5de5aa66cff492888046cc66408:
1. From that copy, run `git apply /path/to/research-only.patch`.
2. Build `c++ -O3 -std=c++17 -pthread -Isrc src/main.cpp src/search.cpp src/board.cpp -o pbrain-human`.
3. Copy protocol_replay.py to a disposable research folder and run
   `GOMOKU_HUMAN_ENGINE=/absolute/path/to/pbrain-human python3 protocol_replay.py`.
   It generates previously seeded engineering boards (not matchup results) and writes
   cost-fixtures.json and cost.json beside the script. To avoid output replacement, use
   a new scratch folder. It prints the actual ELF digest; a local recompile is not an
   original binary identity. No SGFs, models or external service required. Optional
   membership_probe.cpp is built beside the src/ directory (links src/board.cpp) and
   accepts one row per board: stone count followed by zero-based x y pairs.
4. The original control used INFO human_order 0; challenger INFO human_order 1;
   matched ordinary Freestyle, 250ms hard. No unsolicited INFO acknowledgement:
   read YXHUMANORDERINFO; it reports configuration and current history trust, not
   proof a candidate was promoted. See stderr HUMANSESSION / HUMAN1 with
   GOMOKU_HUMAN_STATS=1. Recent history is not reconstructed from ordinary BOARD.

Independent build check: a clean copy of that public src tree, patched directly using step 1, matched every source file for the registered prototype. Step 2 with Debian GCC 14.2.0-19 reproduced the registered ELF exactly: `6c756081b4ae91e6a3f24d7e3f516442ed69de25b95bd969ac65d549184dc35c`. Other toolchains may compile a different binary and must not claim this measured identity. No older Swap2 behavior needs to be restored.
