# Where the new Standard 500 ms pilot was already lost

This revisits the two **completed** games in the [frozen short-clock pilot](../benchmarks/standard-deep-v3-500ms.jsonl) (SHA-256 `27a3e23e928a1446fb7613e12581bf439122529383558361c5a0f3afdb654943`). The void G1 attempt and incomplete G3 are not games here. The audited candidate was `3d14ce1f76173a170e16fed0acc31d66e7d854334bd21de6bbb888e04f3b3f47`. This is neither a new match nor a 20-second result. All coordinates are zero-based x,y, ply 1 is black's first move.

**G1 (candidate black, White wins on ply 62).** The first observed black move allowing a directly proved continuous-four line was B55 [9,6]. But blaming that move would be wrong: *every* one of the 171 B55 choices loses directly. Offline backwards analysis proves B47 [5,4] (428.23 ms) already loses: W [7,5] forces B [7,2]; W [8,5] then wins against all 175 B51 moves. Of those, 171 lose to direct continuous fours, while four initially force a stop by White and are also proved losing after additional checks. On the recorded B53 board only [4,5] and [1,8] escape a direct line. Each creates a four; White must occupy the other square, then all 171 legal black moves lose in both branches. At B47, [7,5] and [8,5] do not have a loss proof in the restricted audit. Neither is proved a draw, winning defense or rescued game.

**G2 (candidate white, Black wins on ply 21).** W12 [5,4] (119.90 ms) already admits quiet B [8,6]. On the resulting W14 board, 205 of 212 legal moves lose directly and the other seven are covered by additional forced/quiet replies. W16 [7,5] (166.09 ms) was not a unique blunder: all 210 legal moves already lose. The five without a direct short refutation all lose after B [8,8] and a verified response for every legal defense. After B [8,8], all 208 W18 moves lose directly. W [6,6] stops the diagonal fork but allows B [8,7], creating vertical winning ends [8,4] and [8,9]. W [8,7], or the actual W [3,8], allows B [6,6], with diagonal winning ends [4,4] and [9,9]. W20 [4,4] was already facing both winning ends. Earlier W10 [4,5] remains unresolved by this particular tree. With 500 ms being the cap rather than a minimum, 119.90 or 58.47 ms for W12/W18 is not itself evidence that extra time would have saved White.

**Offense.** We also looked *before* every candidate turn, not just at losses or alternate opening recommendations. No candidate exact-five continuous-four win was found at any of the 31 black + 10 white decisions within seven attacker turns. Deeper lines and wins requiring quiet moves remain possible.

**How to reproduce.** From repository root:

```sh
python3 tools/audit_fresh_quiet.py > /tmp/standard_v3_fresh_audit.json
cmp /tmp/standard_v3_fresh_audit.json analysis/standard_v3_fresh_audit.json
```

Each positive direct certificate is independently replayed by the [geometric exact-five checker](../tools/audit_standard_vcf.py). A compound cover permits only selected opponent setup moves but expands **every** legal candidate reply, including counterwins. Setup proposals restrict discovery, not validity. A proof found earlier is not necessarily the earliest game-theoretic mistake. Negative results mean unknown. See the [separate bounded quiet-attack prototype](quiet-vct/README.md): it cannot yet discover the above multi-layer proofs live.

[Subsequent independently verified transpositions](standard_v3_g2_commutation.md) extend the second-game certificate earlier to the actual White 10th ply. This supersedes the narrower unknown for that move, not the unknown values of alternatives.
