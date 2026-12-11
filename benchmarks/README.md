# Recorded evidence

**No published candidate has achieved the requested 9/10 benchmark. Records are separated by binary, time limit, rules and colors.**

- [Freestyle, 500 ms/turn](freestyle-smoke-500ms.jsonl): two fully played 15×15 games, one in each color. The candidate lost both (Black in 46 plies, White in 25). Maximum nominal Rapfi skill 100, one search thread, pondering off. The 500 ms wall limit is **not** the final target. Recheck with `python3 tools/match.py audit benchmarks/freestyle-smoke-500ms.jsonl`.
- The manifest records engine hashes and the SHA256 of the original private run file. Local filesystem paths are omitted in this public copy; move sequences, timings and outcomes are unaltered. See [pinned official Rapfi distribution](../docs/rapfi.md).
- No ten-game passing result is claimed for any rule. The preliminary rule/protocol checks in the test suite are not tournament wins.

The two short games expose an actual strength gap under that clock; they do not measure the gap at 20 seconds. Before comparing a new engine revision, fix the opening list, side allocation, binary hashes, and resource limits. Publish all attempted results, including losses and incomplete attempts.

- [Standard Swap2 negotiation and two full continuations](swap2-diagnostic.json): two diagnostic losses after 27 and 55 plies at nominal 150 ms, 3 s hard response deadline. Both engines chose their actual openings. The candidate ended as White in **both** games, even though it opened provisionally only once. Exact-five wins and negotiations can be replayed with `python3 tests/test_swap2_replay.py`. These games contribute **zero** to the 20-second, 5-Black/5-White acceptance suite.

- [Original Standard 20-second series](standard-20s-interrupted.md): eight completed losses. The unfinished ninth game and unplayed tenth game have no result.
- [Search revision 2e46136, Freestyle 500 ms/turn](freestyle-search-v2-500ms.jsonl): two fresh board-completed losses (candidate Black in 54 plies and White in 23). Verified maximum recorded turn times were 478.890 ms and 472.361 ms. No draws, timeouts or unlogged substitute games. These are **not** 20-second results and do not establish improved opponent strength. Recheck with `python3 tools/match.py audit benchmarks/freestyle-search-v2-500ms.jsonl`.

- [Standard search revision aed2dce, 500 ms/turn](standard-deep-v3-500ms.jsonl): a **separate** prespecified four-fixture diagnostic. Only two games were scored (candidate Black lost at 62 plies, White lost at 21). In game 3 Rapfi (White) missed the hard wall deadline on ply 12; no valid move or game outcome, no forfeit credited. Game 4 was not started. A [nonterminal 31-ply initial attempt at game 1](standard-deep-v3-500ms-game01-void.jsonl) stopped on a host interruption and was preserved before restarting that fixture from its original opening; it was not scored. [Closed status and artifact fingerprints](standard-deep-v3-500ms-status.json). Do not rerun the timeout or mix this with the older 20-second Standard results. Recheck with `python3 -B tools/match.py audit benchmarks/standard-deep-v3-500ms.jsonl`.

[Independent tactical analysis of only the two scored games](../analysis/standard_v3_fresh_audit.md) found that threats were already forced well before the final open fours. It found no candidate attacking continuous-four sequence through seven attacker turns at any of the 41 candidate decision points; this does not rule out other or deeper winning plans.

**Not Rapfi:** [original-vs-revised development ladder](ladder-own-vcf-vs-m1-standard-200ms/receipt.json), eight completed 200ms games, 4–4 with Black winning every fixture. No resampling; [replay and scope](../docs/development-ladder.md).

[Ordinary assigned-color, center-first Renju placement](ordinary-renju-29a5e9a2-500ms/receipt.json): two 500ms games on one allowed CPU, stock Rapfi at strength 100 with relevant NNUE loaded. Candidate 29a5e9a2 lost as Black after 50 plies and as White after 31, both exact fives on the board; zero fouls or timeouts. Not a negotiated RIF opening and not a 20-second acceptance sample. [Replay](../docs/renju-placement-diagnostic.md).

[First Pro/Long Pro four-slot diagnostic](../docs/pro-pair-diagnostic.md): three legal Pro moves; Rapfi returned a protocol error on the fourth. The first game is unscored and the other three did not start. No result was replaced.

[Pro/Long Pro v2 with native Rapfi restricted-root moves](pro-longpro-811c02dc-v2-500ms/receipt.json): distinct four-slot profile; up to 420ms nominal and 500ms hard whole transaction, per side. All four completed by exact five: Pro losses as Black (26 plies) and White (25); Long Pro losses as Black (28) and White (51). [Independent replay and controls](../docs/pro-game-v2.md). The previous stopped scope has not been continued, rescored or pooled.

**Not Rapfi, not a played game:** [value-only vs classical development attempt](../docs/value-only-development-screen.md) halted in its initial binary verification before any scored move; no outcome or gate decision.

Two later Standard diagnostics on the shipping candidate also yielded no score. In the [2500ms pair](standard-deep-08b0e60f-2500ms/README.md) only one competitive move was admitted before the opponent response window closed. The [different 2300ms engine / 3000ms wall pair](standard-deep-08b0e60f-margin-3000-2300/README.md) stopped during the first game’s engine setup before any competitive move; its new wire clock was never exercised in play. Both second fixtures were unstarted. Neither series was retried.
