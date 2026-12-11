# Active continuous-four proof at the root

For 15×15 Freestyle or Standard, when the side on move has a provable win by making successive fours (VCF), the search can now return the first verified move rather than trusting pattern value or truncated alpha-beta alone. An attack is verified on the original root: it must win at once, create two genuinely winning points with no defender counterwin, or force one unique block and continue. For Standard, a six-or-longer run is not a win unless a different axis makes exactly five. The search respects ordinary immediate wins/obligatory blocks first; the offensive probe is skipped outside its supported rules or if less than 40 ms remains. The proof search is intentionally incomplete (at most seven attacking turns). An expired or missing certificate means unknown, **not** that the player cannot win.

No extra turn time is granted. The offensive probe uses up to the smaller of 24 ms or 5% of the remaining time, inside the existing tactical window and overall search deadline. Defender screening uses the remainder, not a restarted clock. Only legal first stones with witnesses that replay completely before this cutoff are accepted. This is a tactical capability, not a measured increase in match strength.

## Reproduction

Run `make test`, or just `make build/offensive_vcf_test && build/offensive_vcf_test`. The dedicated fixture specifies two and three attacking turns in advance of testing. It independently counts consecutive stones on each ray and enumerates every defense following each offensive move; harmless rotations, reflections, color swaps and the two rules produce 64 related positive checks, not 64 independently sampled positions. It also checks actual move selection (16 board configurations), immediate counterwins, a crossed five with an overline on another axis, and timeouts and rule exclusions.

Protocol comparison, for the same 16 board configurations and equal warm-up, is:

```sh
python3 tests/offensive_vcf_protocol.py ./previous-engine ./new-engine --ms 150
```

Reported elapsed times include command transmission and collection of an ordinary Piskvork `BOARD` answer. A mismatch with the documented proof start is **not** itself proof that the alternative loses. No real opponent or scored games are involved.

## Recorded comparison

Using the already integrated engine `3d14ce1f76173a170e16fed0acc31d66e7d854334bd21de6bbb888e04f3b3f47` versus the candidate `46f8911edc4804fb0675c7cb26b93d6628e1cc796ee2c81f9a019976f4c2e548`, both selected the documented root on 16/16 configurations, followed the complete forced continuation, and chose an actual winning final move after each possible single winning-endpoint block. Thus these two fixtures show **no** move-choice improvement. Median initial command/response time on this warm run was 1.455 ms vs 0.155 ms, with 2.49 ms vs 0.58 ms maxima; these small figures should not be extrapolated to overall engine speed. The change introduces a positive proof before returning, not a match-strength result.

A second [frozen difficult gate](../analysis/offensive-vcf-hard/README.md) tested three independent families of length 4, 5 and 6. On the actual chosen roots, the older engine retained a replayable continuous-four win in 2/3 and completed it in 1/3; the new one retained and completed 3/3. These are tactical diagrams, **not Rapfi games**.
