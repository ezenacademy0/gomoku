# Real Freestyle opening/midgame moves: chronological human-choice study

A 49-feature linear ranker was more likely than the existing hand-built **move-ordering
score** to rank actual human choices highly on two later months. It did not play any
games. This does **not** compare whole engines or show that a human choice was correct.
Only 15×15 Freestyle, 8–24 stones, with no immediate win for either side, was studied.

| Unseen month | Games / positions | Mean reciprocal rank, incumbent → learned | Top 1 | Top 3 |
|---|---:|---:|---:|---:|
| Oct 2026 | 220 / 2,471 | .5076 → .5689 | 34.0% → 39.0% | 61.0% → 69.2% |
| Nov 2026, independently sealed | 104 / 1,154 | .5660 → .6071 | 39.0% → 43.2% | 69.1% → 73.5% |

Metrics give each game equal weight, and tied ranks receive expected (fractional)
credit. The paired game-bootstrap 95% intervals for MRR gain were +.0462 to +.0763
and +.0176 to +.0642 respectively. In November, 67 games improved, 34 worsened,
and 3 tied. Last-opponent-distance with a center tie-break scored .2106 and .1939,
so the table uses the stronger comparator. All methods rank the **same complete list**
of 201–217 legal vacancies. The incumbent prioritizes its normal local frontier; outside
cells are tied below it. November's black-/white-to-move MRR both increased. The
predeclared thresholds held; quality or frequency of game-winning choices is unknown.

**Scope and independence.** The [Gomoku Party database](https://gomokuparty.com/database/)
designates the anonymized archive CC0 and explicitly permits training. The [monthly
manifest](https://gomokuparty.com/api/v1/database) and [SGF profile](https://gomokuparty.com/database/format.html)
describe published human-only (no Rapfi) games, multiple rules, UTC finish months and SHA-256.
Only games labeled FREESTYLE were admitted. 11 + 292 advertised Aug/Sep Freestyle games
yielded 271 eligible training games, 3,262 positions. October had 265 initially; November 144.
Replay rejects capture, invalid/occupied/out-of-bounds/alternating-color mistakes,
moves beyond a ≥5, or contradictory endings. Non-full reported draws are conservatively
omitted, not called invalid human play; who resigned/timed out cannot be rederived from
placements alone. Whole-game identity, eightfold canonical complete history, first-eight
ordered/color-board prefixes, and repeated colored positions were excluded across time.
There are no player identities, so overlap by *person* cannot be tested. A single linear
softmax fit on Aug/Sep reached its predeclared 60-iteration cap; no validation or test
refit/tuning. No raw SGF, identifiers or game-by-game predictions are redistributed.

**Reproduce offline.** Request the three original file URLs given by the official
manifest, verify the SHA-256 constants in prepare.py and keep as raw/aug.gz, raw/sep.gz
and raw/oct.gz locally. This is an optional offline research tool; not needed by the
engine. Use Python with NumPy and SciPy (already present for this study), and C++17.
From this folder with REPO pointing to a matching checkout (search.cpp Git blob
a5b4b927035adabfa4860fa01a49bc1256d85f36), compile:
`c++ -O3 -std=c++17 -pthread -I"$REPO/src" human_features.cpp "$REPO/src/board.cpp" -o human-features`.
Use `python prepare.py` then `OPENBLAS_NUM_THREADS=1 python metrics.py` with the supplied
frozen learned.json. To refit for reproduction, use a separate clean directory *without*
learned.json and run fit.py after preparation. The reviewer independently verified the
November SHA-256 cb0ebc1b662df463652bf499fe63a284cc434afa2c4fad1b27b9af457d82aca3;
no November files or raw positions are required to inspect the included aggregate.
The learned.json SHA-256 was a342d44c0eb3f32f37e98be9873bfd4029b6a91e19a4558362da10785ba6e3d0
before either later month was scored.
