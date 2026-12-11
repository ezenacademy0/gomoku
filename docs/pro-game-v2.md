# Pro / Long Pro diagnostic game runner, v2

**Status: four completed short-clock diagnostic games on candidate 811c02dc, after fake-actor and offline validation.** This 15×15 exact-five runner is separate from the stopped v1 profile and its original audit. It never substitutes moves or retries a decision.

Each fresh scope commits to four slots: Pro with candidate Black then White; Long Pro with candidate Black then White. Black must actually return the center, White freely chooses its second move, and Black must choose its third at Chebyshev distance ≥3 or ≥4 respectively. Candidate confirms its opening capability. Stock Rapfi uses the official pinned Standard NNUE release; only its restricted third move temporarily enables the entire board minus the central square. Each game starts from empty with fresh processes. An engine receives BEGIN or an initial full BOARD, then exactly one TURN for the latest opposing stone.

Both sides have a **single hard 500 ms wall clock**, which includes readiness, configuration/mask, one search command, reply, post-readiness and any restoration acknowledgement. The maximum nominal engine clock is **420 ms**, further reduced if needed to leave 45 ms for completion. Stock Rapfi's two-marker FIFO fence retries *only* idle identity probes, drains duplicate acknowledgements and does not retransmit a decision. The known synchronous project candidate uses one exact ABOUT acknowledgement. A partial write, unexpected coordinate, missing fence, overtime, failed mask restoration, illegal move or dirty exit voids the attempt and stops the entire scope. Broken processes are destroyed, not reused. CPU3 is shared, one thread is requested, pondering is off, and no hardware exclusivity is claimed.

The live exact-five referee stops on the first five, rejects postterminal moves and permits an overline without winning on that axis. A full board without a five draws. Only a terminal game passing the independent geometric replay, actor/clock/cleanup audit and clean exits gets a color-attributed result. This is **not** a 20-second acceptance profile. Every predeclared slot has a fresh identity; an external copy of the manifest hash must precede any separately authorized use. Journal files, start marker and receipt are exclusive-create. A failure leaves unstarted slots visible and any interruption unsealed, never resumable.

**Verification:** `python3 -m unittest discover -s tests -p 'pro_game_v2_test.py' -v` exercises fake Black and White wins under both actual-color assignments in both variants, draw, overline, startup/turn acknowledgements, no-repeat timeouts, stale and occupied replies, mask restoration failure, journal tampering, immutable receipts and global stopping. The companion async transport has three separate tests. Offline replay of the earlier immutable native trace `41266a74…` through both v2 judges returned no winner after ply 11 and White's exact five after ply 12: (0,5),(1,6),(2,7),(3,8),(4,9). The older synthetic nonterminal guard still correctly records its own stop; no earlier record was rescored. Use `python3 tools/pro_game_v2.py --help` for CLI details. Stage/run require a separate decision and must never target v1 evidence.

## Recorded one-shot outcome (not a qualifier)

A separately preregistered v2 scope, `17e47ed0f8d2bc0fd7999096b3226b312a66646f2b3457abd640925f6a3df753`, used candidate `811c02dc78fa20e37c5d08327aec034706c88c294f2466b8c5a0158151f3b122` and unmodified pinned Rapfi 250615. **Do not pool these with v1**: the candidate changed, and both engines now have the same 420 ms nominal cap within a 500 ms hard transaction. There were no replays or retries.

| Variant | Candidate color | Plies | Outcome | Who chose B3; coordinate (zero based) |
|---|---|---:|---|---|
| Pro | Black | 26 | Rapfi exact five as White | Candidate (7,10) |
| Pro | White | 25 | Rapfi exact five as Black | Rapfi (6,4) |
| Long Pro | Black | 28 | Rapfi exact five as White | Candidate (7,11) |
| Long Pro | White | 51 | Rapfi exact five as Black | Rapfi (6,3) |

The candidate lost its one Black and one White fixture in each variant; no timeouts or draws occurred. All four W2 choices were (7,6), made by the relevant engine on an unrestricted board, not imposed by the referee. For Rapfi's B3, the variant-specific central square was masked and restoration was acknowledged before the next move. Peak measured whole-turn wall time across these four games was 410.759 ms. This demonstrates end-to-end opening/terminal handling under these conditions, not a reliable win rate and not achievement of the 20-second benchmark.

Evidence: `benchmarks/pro-longpro-811c02dc-v2-500ms/`. The receipt SHA-256 is `4838d4535a635a95727fe947aef5857c5a1160f81be2a9664df19414766dfc5e`. A standalone verifier with no engine or match/referee imports reconstructs the openings, TURNs, both readiness barriers, clocks, mask acknowledgements and terminal exact-five lines directly from the committed journals:

```sh
python3 tools/verify_pro_pair_17e47ed0.py benchmarks/pro-longpro-811c02dc-v2-500ms
```
