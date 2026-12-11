# Recorded evidence

**No published candidate has achieved the requested 9/10 benchmark. Records are separated by binary, time limit, rules and colors.**

- [Freestyle, 500 ms/turn](freestyle-smoke-500ms.jsonl): two fully played 15×15 games, one in each color. The candidate lost both (Black in 46 plies, White in 25). Maximum nominal Rapfi skill 100, one search thread, pondering off. The 500 ms wall limit is **not** the final target. Recheck with `python3 tools/match.py audit benchmarks/freestyle-smoke-500ms.jsonl`.
- The manifest records engine hashes and the SHA256 of the original private run file. Local filesystem paths are omitted in this public copy; move sequences, timings and outcomes are unaltered. See [pinned official Rapfi distribution](../docs/rapfi.md).
- No ten-game passing result is claimed for any rule. The preliminary rule/protocol checks in the test suite are not tournament wins.

The two short games expose an actual strength gap under that clock; they do not measure the gap at 20 seconds. Before comparing a new engine revision, fix the opening list, side allocation, binary hashes, and resource limits. Publish all attempted results, including losses and incomplete attempts.

- [Standard Swap2 negotiation and two full continuations](swap2-diagnostic.json): two diagnostic losses after 27 and 55 plies at nominal 150 ms, 3 s hard response deadline. Both engines chose their actual openings. The candidate ended as White in **both** games, even though it opened provisionally only once. Exact-five wins and negotiations can be replayed with `python3 tests/test_swap2_replay.py`. These games contribute **zero** to the 20-second, 5-Black/5-White acceptance suite.

- [Original Standard 20-second series](standard-20s-interrupted.md): eight completed losses. The unfinished ninth game and unplayed tenth game have no result.
- [Search revision 2e46136, Freestyle 500 ms/turn](freestyle-search-v2-500ms.jsonl): two fresh board-completed losses (candidate Black in 54 plies and White in 23). Verified maximum recorded turn times were 478.890 ms and 472.361 ms. No draws, timeouts or unlogged substitute games. These are **not** 20-second results and do not establish improved opponent strength. Recheck with `python3 tools/match.py audit benchmarks/freestyle-search-v2-500ms.jsonl`.
