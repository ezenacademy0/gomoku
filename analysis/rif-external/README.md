# Two mixed-policy Classic RIF openings, not two played games

Two independent seats actually negotiated all five decisions up to W6; **neither fixture continued into a placement game**. One participant ran the [candidate opening policy](../rif-policy/README.md). The other was explicitly **Rapfi 250615 + external RIF adapter `rapfi250615-rif-static-multipv-v1`**, not native RIF support. Both provisional seat assignments were sealed before the live processes started, and were not replaced to obtain a desired color outcome.

| Provisional A | Real color decision | B5 offered by eventual Black | Choice and W6 by eventual White | Slowest action |
|---|---|---|---|---:|
| Candidate | External B swapped to Black after stock's static Black score **+186** for the supplied triplet | (8,8) **+427**; (8,5) **+296** | Candidate selected B (8,5), played W (4,9) | 17.13 ms |
| External | Candidate B stayed White | (8,4) **+150**; (7,6) **+66** | Candidate selected B (8,4), played W (7,6) | 89.56 ms |

B5 scores are stock Rapfi's Black-to-move depth-3 search values. White's candidate policy independently valued the options; it is not instructed to minimize **Rapfi's** scores. The candidate's first triplet was (7,7), (7,6), (6,6); its fourth in that fixture was (6,7). In the other fixture, external A queried **all 26** legal triplet classes in a single 89.56 ms action: scores ranged from −175 to +489, unique closest to zero was −5 at (7,7), (6,6), (9,5). Candidate W4 was (8,6). Both openings ended legally. **Both final Blacks happened to be the external policy.** Its W4 and terminal-White branches were tested with fake transcripts, not exercised live in these two fixtures. The [earlier fixed-offer terminal experiment](../rif-terminal/README.md) is separate.

**What belongs to stock Rapfi?** The [TRACESEARCH implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp#L1167-L1200) supplies the Black-POV neural static value labeled *Evaluator Eval[Black]*, not a probability or searched evaluation. The external adapter ranks triplets by smallest absolute value (tie: canonical coordinates) and swaps iff Black's value is positive. It does not ascribe those negotiations to stock. Black B5 proposals are the two distinct roots of **one** [stock full-board MultiPV search](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/ab/search.cpp#L275-L307), subject to RIF symmetry/legality. Node counts were 6 vs 10 and 7 vs 10 respectively; equal completed root depths do not guarantee equal per-option work. All ordinary searched branches used root depth 3, one thread, strength setting 100, no pondering; this shallow *diagnostic* is not maximum-strength opening play. Unavailable, tied, equivalent or depth-mismatched offer output fails closed instead of inventing alternatives.

Each actual decision, including all 26 static queries or both subsearches for terminal White, shared **one 500 ms** host clock. Only generic warmup, load confirmation of both pinned Renju NNUE files and initial TT clear were outside it. All ten actions were on time; all four processes exited cleanly, CPU 2. The [scope](locked/scope.json) contains both software identities and hash pins; [raw requests, outputs and handoffs](locked/evidence.json.gz) are offline-replayable. Scope SHA-256 `9c46f4d8aa5c2696514eef540c1fe3f74a0145ee7060684a8bed4ff11bad9b25`; compressed evidence SHA-256 `9bd65f0fd9faaeeea4c5cc8b564539c47bfa046a08882d52b6e2d310e58d0292`. Source/output consistency and reported host timings are not remote attestation.

From the repo root, if installed in `analysis/rif-external/`:
```sh
d=analysis/rif-external
python3 -B "$d/test_assisted_rif.py"
python3 -B "$d/test_assisted_replay.py"
python3 -B "$d/assisted_rif.py" audit "$d/locked"
```
These commands do **not** invoke Rapfi. The five fake-protocol test methods were run before the live scope was launched. Two additional offline ledger tests check both actual terminal states, binary/trace seals and six variants of damaged evidence. Neither advance to a live match nor coverage for Yamaguchi/Soosõrv/Taraguchi is implied.
