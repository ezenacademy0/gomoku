# Blind middlegame decisions: standard 15×15 exact-five

**Both arms chose the same independently proved winning move on all six boards.** The tree mode did not improve the paired W/L/U result (each: 6 W, 0 L, 0 U); it did activate neural best-first search on both quiet pivots, with all defensive responses covered by independent certificates. No games played. No strength, production eligibility or real-world mistake rate follows.

| Frozen slot and side to move | Legal choices | Proven W / L / unknown | Actual control and challenger move (x,y) | Challenger source |
|---|---:|---:|---|---|
| Reciprocal race, Black | 203 | 1 / 199 / 3 | (6,6), W | Existing own-VCF guard |
| Reciprocal race, White | 200 | 6 / 192 / 2 | (6,5), W | Existing own-VCF guard |
| Deeper direct fight, Black | 193 | 6 / 187 / 0 | (5,7), W | Existing own-VCF guard |
| Deeper direct fight, White | 194 | 1 / 192 / 1 | (3,6), W | Existing own-VCF guard |
| Quiet clamping pivot, Black | 201 | 1 / 196 / 4 | (7,7), W | tree_proof, 282 policy maps/282 value calls |
| Quiet gap-block pivot, White | 200 | 1 / 197 / 2 | (8,8), W | tree_proof, 205 policy maps/205 value calls |

The six deterministic first-eligible slots came from 3, 6, 10, 1, 1 and 1 seeded proposals. Four are synthetically sampled fights, two are explicitly composed crossings with unrelated additional placements. None starts with a current exact five or either side able to win on their next placement. Pivots do not create a four, but alternative choices can hand the opponent a short win; 200 and 199 legal defender moves respectively were covered following those pivots. Across the whole suite 1,179 of 1,191 root choices have independent W or L evidence; 12 are **unresolved, not draws**. For the third slot every legal choice has a proved outcome. No inference about unknown choices or arbitrary middlegames. Some certificates for individual root choices are longer than the shortest root proof; every forced line respects five attacker turns, counting final exact five. Source corpus and per-positive replay frozen before querying candidates. All six supplied chronological histories checked for alternating colors, no duplicate stones, and no prior win. Independent check for known earlier datasets available in overlap.py; it is not an assertion about unobserved corpora.

Binding clock [protocol](PROTOCOL.md) is 200ms hard in both arms, superseding the provisional 500ms in the generation-time [registration](PREREG.md) before either arm was queried. One neutral 8-stone warm-up, separate from grading, on every fresh process. Cold neutral latency control 167.230–167.303ms, challenger 161.477–163.010ms: ordinary neural tree activated in 6/6 challenger warm-ups, 906–1,521 map/value calls, no fallback. Scored post-RESTART response latencies control 0.521–3.900ms vs challenger 0.033–30.196ms. 6 scored independent pairs, 0 timeouts or illegal moves. The tree was not needed for 4 of the 6 scored challenger choices, which came from its pre-existing positive VCF guard with zero neural calls. The two actual neural tree proofs took 490 visits / depth 12 and 404 visits / depth 3. Do not use this warmed 200ms benchmark as a claim about cold 150ms release readiness. Primary evidence is the independently verified fate of actual moves, not timing.

## Which binary was tested?

The immutable protocol calls SHA-256 **a64cc0d2…** a “production SHA”: it identifies the release-mode ELF of the **private prototype**, not the shipped **08b0e60f…** engine. Both scored arms were the very same private ELF with its option off/on. The option-off result is an in-binary control; this was not a separate measurement of the shipped ELF. No policy/value module or weight is delivered with this evidence.

## Reproduce without a candidate
From the repository that contains tools/audit_standard_vcf.py and tools/freeze_pro_policy_gate.py:
    
    taskset -c 1 python3 -B freeze_gate.py /path/to/gomoku/tools frozen.json
    python3 -B verify_gate.py frozen.json
    python3 -B overlap.py frozen.json /path/to/gomoku /path/to/registered/trainer/corpus.json

The independent verify step needs only Python's standard library and frozen.json; no model or game engine. The generator requires the two hashed proof sources and their ordinary local dependencies. The first generator accepts only if the vacuous low-index move admits a losing proof, then classifies every legal root choice. Rejected proposals, certificate indices, histories, rule and proof bounds are preserved.

## Optional local private reproducibility
The pinned compiled engine, local model modules and model weight are NOT redistributed here. The harness rejects changed hashes; uses one frozen executable with GOMOKU_PUCT=0 or 1 and records activation vs fallback. Raw captures remain local. Do not rerun this closed gate to try for a better result.

    taskset -c 1 python3 -B pair.py frozen.json /path/to/pbrain-puct /path/to/policy-private.so /path/to/value-private.so /path/to/weight-directory new-result.json

Corpus SHA256 adb099d834a54f77b114a233cb090ce7ebe631768128e1fda1d222b3aa3ac292; paired receipt 3de5b7207bc3323fa59f5e7fd6ddc891fb8936c9e18ce79124dddad14681e08e. See result.json for exact timings, scoring, and per-branch diagnostics.
