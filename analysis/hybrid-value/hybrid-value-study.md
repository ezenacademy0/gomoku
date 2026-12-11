# Optional shared neural evaluator: verified, not promoted

We tested an original candidate’s search with a third-party **static board value** at quiet leaves. The external component provides win/loss/draw probabilities, never a move, search result, policy or proof. The candidate retains its rules, legal-move order, forced replies and mate checks. In this experiment we found no demonstrated improvement in move quality, and the candidate completed fewer search plies under the same clock. The default is unchanged.

### Provenance and interface

[Rapfi release 250615](https://github.com/dotb1ue/rapfi/releases/tag/250615), [source commit 1be1551](https://github.com/dotb1ue/rapfi/tree/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230), pins the Networks submodule to [918b757](https://github.com/dotb1ue/rapfi-networks/tree/918b757a129258e9e765f77fe17d507c2bb1a60b). At that revision the [README](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/README.md) designates the weights [CC0-1.0](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/LICENSE). All four installed release weights matched their pinned Git blob IDs; see the [SHA-256 manifest](nnue-source-manifest.json). Standard’s SHA-256 is `84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d`. The [upstream inference implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/eval/mix9svqnnue.cpp) is **GPLv3-or-later**, not CC0. An optional module boundary is not a license exemption. This note does not distribute that implementation, executables or weights; the native build was a private lab experiment, not a publicly reproducible binary release.

For 15×15 Freestyle/Standard and ordinary Renju, load the matching rule and color weights, reconstruct a position with the absolute side to move, and push/undo each move in both point-of-view accumulators. A quiet leaf uses round(100000 × (Pwin−Ploss)) for **the mover**. The independent referee handles terminal outcomes. Unsupported rules, openings and board sizes retain the original search. To check the underlying values independently, the [stock static diagnostic](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L1154-L1227) can load a board via YXBOARD and print Evaluator Eval[Black] via TRACESEARCH without choosing a move; exchange win/loss when White is to move. Any game using these weights must be identified as sharing its evaluator with Rapfi, not as independently trained.

### What the measurements establish

| Test | Result |
|---|---|
| Native backend, three supported rules | All 96 stock scalar values matched; W/L/D within 0.00005 of the rounded trace. All 1,536 child logits matched fresh replay after make/unmake. |
| One-core native latency | ~2.4–2.6µs for value only; ~6.0–6.4µs for move + child value + undo. A full static debug query was ~3.55ms, not a practical leaf API. |
| New independent, exactly solved Standard endgames | Same optimal move on 4/4 boards at depth 3 and 4/4 at 150ms. Nine or ten empty intersections; no evidence of improved early play. |
| 36 new early/midgame Standard boards, 150ms | Six moves changed, but certificate labels matched on all 36: each engine selected 13 proved wins, 3 proved losses and 20 unresolved moves. Unresolved is not a draw or a safe move. |
| Cost in the actual engine | On 15 eligible novel boards, 10/15 D3 choices changed without ground-truth labels; pooled D3 wall 32.1→81.9ms. On 20 mixed positions × two 150ms passes, aggregate completed depth fell 265→245; all replies under 129ms after setup. Hybrid startup 111–159ms outside turn timing. Missing helper exactly matched original D3 choices, scores and nodes 20/20. |

No loss rescue should be credited at historical Standard G7 ply 49: the deeper independent proof covers **all 177 legal moves**, including the different moves selected by the two engines. Earlier direct-only certificates did not settle this.

Frozen control/hybrid SHA-256: `38f7a6c9e55388c5263b676d0a9b2fb1a7040b37fee25218aa23ac20f269b919` / `85a23307a29ad16ed7a93b61f8e00bbc547f54005420ee016621769130f7643b`. A separately approved, color-balanced candidate-vs-control diagnostic would answer a different question. None of the results above is a match, a win rate, or a qualification result.

The four dense exact boards and all recorded choices are [available here](exact-four-inputs.json), with [per-binary responses](exact-four-choices.json); run `python3 -B analysis/hybrid-value/verify_exact_four.py` to independently recompute all 38 exact root outcomes without loading the neural model.

The separately authorized [development comparison](../../docs/value-only-development-screen.md) subsequently stopped before move one: no games scored and no playing-strength result.
