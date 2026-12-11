# Static policy/value PUCT: correct on these examples, no improvement over the incumbent

A private challenger uses an original best-first tree for ordinary 15×15 Standard,
not a model-picked opponent move. On six independently certified middlegame decisions
and five exactly solved late decisions, it **never selected a better-known outcome
than the existing engine**. Three changed choices were alternative verified draws.
The most serious readiness issue was a cold 150ms turn that failed to activate the
model before the internal deadline. Do not promote this prototype or infer wins
from these fixtures; no competitive games were played.

## What was actually compared
Same frozen POSIX executable in both arms, SHA256
`a64cc0d2333381e863ce5fa146d2ac39b74c6dc9ab746a22e00acf9b1eb682df`.
Control used the original serial alpha–beta evaluation and search with the
long-clock option off (search source SHA256 `1e7425429470b3f27bbdf652ea904a50d499e7b9f49474e86ff215525c5135e1`).
Challenger used normalized static policy logits and static side-to-move W−L to
allocate visits, with negation when backing up from child to parent. No opponent
search, moves, database, or opening book. It retains every legal move except
where the referee directly establishes a compulsory defense. Existing exact
win/block and positive VCF guards were preserved; shorter root-child positive
refutations and exact tree propagation are separate from neural estimates. It
did not compose the incumbent's general defensive beam search with PUCT. A draw
and unknown move can compete by visits if no proven win is available; a disproved
loss is avoided whenever a non-disproved move remains. A proof is never claimed
for an unevaluated branch. Four isolated two-color signed backups, three solved/
unknown state transitions and an exact-five overline control passed.

Static inference used the pinned [upstream GPL-3.0-or-later native implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/eval/mix9svqnnue.cpp)
with the [Standard weights documented CC0 by the upstream network repository](https://github.com/dotb1ue/rapfi-networks/blob/918b757a129258e9e765f77fe17d507c2bb1a60b/README.md).
The host did not learn the weights. The two private modules and weights remain
outside the repository; this report does not grant any distribution rights and
contains no third-party binary, source or weight data.

| Frozen decision bank | Alpha–beta actual choices | PUCT actual choices |
|---|---|---|
| Six 20–34-stone middlegames with certified winning and losing alternatives | Six certified wins | Identical six certified wins. Four returned by the verified existing offensive guard, not neural search; two by activated tree proofs. |
| Five 9/10-empty late games, full-width W/D/L for every legal move checked by two independent methods | Two optimal wins, three optimal draws | Same five optimal outcomes. Both wins were the SAME guard choices. The three actual alternative moves were different but equivalent draws. |

For the two independent quiet winning pivots every legal defender response after
the chosen move was verified (200 and 199). For the three late draws the challenger
searched approximately 1,750–2,725 visits each, taking about 161ms vs 1.2–2.2ms
for the control; greater work did not change objective quality. The dense generator
targeted six new diagrams under a 25s generation wall. It yielded five after 2,754
trials: only that exact prefix was recovered, with no substitutions. Per-root result
SHA256 `b195eb90340fa6d508777bf94415ac42bf23e62ce1460d7a0cf08fdb137f2b65`;
paired full-width outcome log `10979f843dbc3b6ca61a367cdf5ec216a92dbee1e0635b73a02807a5b681d263`.

## Clock and activation
Both graded banks used matched 200ms strict wire clocks, single-threaded ordinary
Standard, separate fresh PBrain processes, and the SAME bank-specific unscored
nonempty warm-up before RESTART and grading. Dense-bank manifests recorded the
actual process executable SHA, standard model SHA before and after, challenger-only
mapped helper SHA values, symmetric handshake, warmup/target clocks and activation.
All 10 dense processes matched identities and all graded boards in both banks had
legal timely outputs, with no fallback. On an unrelated non-graded varied sample,
a subsequent warm process recorded 12 ordinary tree decisions, one tree proof and
one offensive guard at each of 150/200ms. Observed maximum return was 121.5/161.7ms.
These are observations, not hard realtime guarantees.

**A separate 150ms initial activation gate failed.** In a fresh process, loading the
two native components exhausted the internal search deadline; telemetry showed
`init_clock, fallback=1, maps=0, values=0`, returning legal (0,0) without tree
evaluation. This was neither a valid PUCT decision nor a quality score. Warmed 200ms
results never erase that failure. Without the backend, an explicit fail-closed
diagnostic emitted `backend` and used the remaining clock for the incumbent. Other
rules remain under the existing engine. Neither tested bank provides evidence of
stronger ordinary opening play or head-to-head strength.
