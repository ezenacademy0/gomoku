# Rapfi opponent: provenance, setup and rule boundaries

This is an opponent, not the candidate engine. No upstream code, binaries, books, or weights are vendored. A working protocol handshake is **not** a win, a full match, or a strength result.

## What was pinned

At the 2026-12-11 check, GitHub's [latest stable release endpoint](https://api.github.com/repos/dotb1ue/rapfi/releases/latest) returned [release 250615](https://github.com/dotb1ue/rapfi/releases/tag/250615), published 2025-06-15. The tag resolved to [1be1551ced57e38d53ed58f6d74bf6f8b4bdc230](https://github.com/dotb1ue/rapfi/tree/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230). This pins the stable release, not the moving development branch. Re-check the release endpoint before calling a future result “latest”; don't mix releases in a series.

Download the [official engine package](https://github.com/dotb1ue/rapfi/releases/download/250615/Rapfi-engine.7z). The release API published SHA-256 `1a3e24024062a153ac079060ee9589a37c6bdd1ecc54fed3908793c519594e05`; the 36,786,619-byte local download matched. Example (Linux, curl + 7-Zip; run outside the repo):

```sh
mkdir rapfi-250615 && cd rapfi-250615
curl --fail --location --output Rapfi-engine.7z https://github.com/dotb1ue/rapfi/releases/download/250615/Rapfi-engine.7z
printf '%s  %s\n' '1a3e24024062a153ac079060ee9589a37c6bdd1ecc54fed3908793c519594e05' 'Rapfi-engine.7z' | sha256sum -c - || exit 1
7z x Rapfi-engine.7z
# Use this variant only on CPUs advertising the required AVX512 VNNI flags;
# the archive also has AVX2 and SSE builds.
chmod u+x pbrain-rapfi-linux-clang-avx512vnni
printf 'ABOUT\nSTART 15\nEND\n' | ./pbrain-rapfi-linux-clang-avx512vnni
```

Keep executable, `config.toml`, `model210901.bin`, and four `mix9svq*.bin.lz4` files together; launch in that directory to avoid fallback. Check actual “load weight from ...” messages on a nonempty position. [Upstream setup and licensing](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Readme.md) and [license](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Copying.txt).

| Verified release file | SHA-256 |
|---|---|
| pbrain-rapfi-linux-clang-avx512vnni | b1e313a98d8c6d683ecd6e0b2c1f976aee9f643636b20fead44ff89453567801 |
| config.toml | 32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c |
| model210901.bin | 2fa08cb15cf240d9533548c3e011b03d46809f6858362e97ee873d0632aa2015 |
| mix9svqfreestyle_bsmix.bin.lz4 | 6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62 |
| mix9svqstandard_bs15.bin.lz4 | 84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d |
| mix9svqrenju_bs15_black.bin.lz4 | 7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec |
| mix9svqrenju_bs15_white.bin.lz4 | a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e |

## Strength and fair limits

The [search options](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchcommon.h) define **100** as maximum skill (no intentional weakening). A reproducible 20-second-per-move configuration sends `INFO strength 100`, `INFO timeout_match 0`, `INFO timeout_turn 20000`, `INFO pondering 0`, `INFO thread_num N`, and the rule ID below. Turn-only semantics are explicit in the [implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/search/searchcommon.cpp). Do not set a smaller hidden match/depth/node limit. Choose and record CPU allocation, actual parallelism, available RAM/hash budget and openings **before** a qualifying run. Equal **available** resources (not artificial weakening of the opponent); disabling pondering prevents using the opponent's clock. Maximum nominal skill does not make a one-thread, short-clock smoke run a full-strength acceptance match.

## Native support is not referee support

The [protocol implementation](https://github.com/dotb1ue/rapfi/blob/1be1551ced57e38d53ed58f6d74bf6f8b4bdc230/Rapfi/command/gomocup.cpp) recognizes these relevant settings. **Unknown rule IDs emit an error and reset to freestyle**. Reject such games rather than reporting them under another rule.

| Requested contest | Evidence and requirements |
|---|---|
| Freestyle, Standard, Renju | Native `INFO rule 0,1,4`, respectively. Each still needs its own referee, openings and colors. Renju black fouls need a correct adjudicator. |
| Swap2 | The [Gomocup Swap2 event](https://gomocup.org/news/experimental-tournament-update-2021/) uses **exact five**. Keep `INFO rule 1` and send `SWAP2BOARD`: the function updates only the opening subtype, not the base rule. Do **not** use `INFO rule 6`, which selects freestyle + Swap2. The pinned Rapfi reader needs chronological `x,y,1/2` tags, unlike the published `x,y` dialect. The referee must manage actual color assignments; seat is not final color. |
| Taraguchi-10, Soosõrv-8, Yamaguchi, RIF opening | No named native protocol mode in this release. Full games require verified opening-specific proposals, color changes/choices and restrictions, plus an agent to make genuine choices for Rapfi rather than hard-coded handicaps. Using Renju on an already assigned board only tests that continuation. |
| Pro / Long Pro | No named native mode. Specify variants separately or state exactly which is tested; enforce the placement constraints on both engines. A post-opening board is not proof of full opening support. The [dedicated one-game adapter](pro-match.md) had both real engines play opening plies under the specified constraints; no complete Pro/Long Pro real opponent result is claimed. |
| Caro / Gomoku+ | No named native mode. Agree on exact variant and edge/block/overline semantics before scoring. A freestyle/standard match, or an external Caro judge alone with an unaware opponent, does not establish a native Caro benchmark. |

## Observed opponent-only smoke checks

On Linux x86-64 with the release AVX512-VNNI executable, `ABOUT` reported `0.43.01 (clang++ 19.1.7 on Linux SSE41 AVX2 AVX512 BMI2 VNNI)`. `START 15` returned OK. In separate processes under rules 0, 1, and 4 at full skill, one thread, 20s/turn, each correctly loaded the rule-specific NNUE weights and answered `6,7` on the same immediate win: black at (7,7), (8,7), (9,7), (10,7); white at (1,1), (3,1), (1,3), (3,3); black to play. Rule 4 loaded both black and white weights. Under rule 1, `SWAP2BOARD` on an empty position yielded a three-stone offer; 3- and 5-stone inputs yielded a legal SWAP decision and the 3-stone search loaded the **standard**, not freestyle, network. Decision probes were at 200ms/turn and were not games. `tools/swap2.py` verifies each action and assigns final colors. If preloading weights, both engines should be given a neutral unscored position and reset before the match; on Rapfi, `YXHASHCLEAR` followed by `RESTART` cleared the transposition table, returned OK, and a forced move remained immediately available. No result from these checks belongs in the candidate's W/D/L.

## Stable release versus development head (2026-12-11 recheck)

The [latest published release](https://api.github.com/repos/dotb1ue/rapfi/releases/latest) remained **250615** (`1be1551…`). The upstream [development branch at this recheck](https://github.com/dotb1ue/rapfi/tree/1387d11312190ec66665d361ff07a7c70221b78a) instead pointed to **1387d113**, dated 2026-10-23, after the release. The [rule types at that commit](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/core/types.h) still enumerate Freestyle, Standard and Renju, and the [protocol mapping](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/command/gomocup.cpp) still rejects unsupported rule IDs rather than adding Caro or the four requested advanced Renju openings. All match records here are against the official **stable distribution**. **No scored game here used the newer development head.** A future development-build comparison must pin its own source/binary/environment and weights and start a separate series.

A [locally built 0.44.01 development snapshot](rapfi-development-1387d113.md) subsequently passed a single Standard static-NNUE capability check (no move or game).
