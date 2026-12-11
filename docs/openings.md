# Opening and board-rule contract

A board can be legal yet come from an invalid opening. A benchmark needs both a
**board referee** (legality and wins) and an **opening referee** (which person
offers, places, selects, or exchanges which stones). Never relabel a fixed
starting diagram as a completed competitive opening. Pin the exact variant
in the match manifest *before* seeing the games.

## Pro / Long Pro: reference implementation

`tools/pro_opening.py` validates complete or partial zero-based 15×15 move
histories from an empty board and checks the exact-five terminal condition.
For example, to replay a legal Long Pro opening:

```sh
printf '%s\n' '[[7,7,1],[0,0,2],[11,7,1]]' | python3 tools/pro_opening.py long-pro
python3 tests/test_pro_opening.py
```

- First player plays black at (7,7); white may choose **any** empty point.
- On move three black must play outside the central **5×5 (Pro)** or
  **7×7 (Long Pro)** square. The Chebyshev distance from (7,7) must be
  at least 3 or 4, respectively. Corners of the restricted square are
  restricted too. Subsequent turns allow any empty point.
- This project explicitly pairs both protocols with *exact-five*: either
  color wins with a contiguous maximal run of five on any axis. A run of
  six alone is legal but does not win. Full board without any winner: draw.
  The board ref does not implement UI claims, resignation, or clocks.
- Sources: RenjuNet's [Pro rule](https://www.renju.net/rule/7/),
  FlyOrDie's [Pro and Long Pro rule description](https://www.flyordie.com/gomoku/rules)
  and the [RIF Gomoku board and win definition, art. 1](https://www.renju.net/gomokurules/).
  Long Pro here is a separately named project profile, not presented as a
  separate RIF-rated world championship.
- Integration contract: `ProReferee("pro" or "long-pro").play(x,y,color)`
  raises `ValueError` on an illegal move. `winner` is 1 or 2 for a win, 0
  for a full-board draw, and `None` while playing. There is no API for setting
  the board or skipping the opening. The standalone replay tool does not launch
  engines, monitor clocks, or establish that Rapfi chose the third stone.
- Report **separate** Pro and Long Pro results (five candidate-black and five
  candidate-white games **for each** if evaluating both), not a pooled score.
  For full-opening results, require the engines under test to choose freely
  among legal moves, including white's second ply and black's restricted third.
  A GUI/book/adapter choosing either move on behalf of an engine changes the
  experiment: report it as a preset-opening or composite-player diagnostic,
  not native full-opening support. The obligatory center placement differs:
  it has exactly one legally possible move. Keep timestamps and who chose each
  action; don't count adapter/protocol errors or unsupported play as board wins.

## Other named variants: requirements for a full-opening report

These are requirements for certification, not a claim that every protocol is
implemented. Standard PBrain coordinate returns alone cannot encode an offer
or a swap: explicit engine and referee support is needed.

| Variant | Critical distinction | Primary reference |
|---|---|---|
| Taraguchi-10 | Multiple opportunities to switch sides; the alternative fifth-move branch offers ten inequivalent points. A fixed five-stone start skips those decisions. | [RenjuNet](https://www.renju.net/rule/25/) |
| Swap2 | First player offers B/W/B. The responder chooses a color or adds W/B, after which the first player chooses. White moves next. | [RIF Gomoku rules, art. 2](https://www.renju.net/gomokurules/) |
| Soosõrv-8 | One of 26 initial patterns, a swap decision, fourth move with a count of 1–8 fifth alternatives, another swap decision, then non-equivalent offers and a selection. | [RenjuNet](https://www.renju.net/rule/24/) |
| Yamaguchi | First player declares the number of fifth-move offers with the opening, before the responder's color decision. | [RenjuNet](https://www.renju.net/rule/5/) |
| RIF opening | Treat this entry as the classic opening with a swap and exactly two non-equivalent fifth-move alternatives; distinguish from generic Renju board play. | [Classic](https://www.renju.net/rule/1/), [RIF §12](https://www.renju.net/rifrules/) |
| Renju board | Black forbidden moves include overline, double-four, and real double-three, subject to exact-five precedence and §9.3. White may win with an overline. Name the opening and draw/pass policy separately from the board rule. | [RIF §§3, 9](https://www.renju.net/rifrules/), [Gomocup tournament modifications](https://gomocup.org/detail-information/) |
| Standard / Freestyle | Use separate identities: exact-five vs. five-or-more for either color. | [Gomocup](https://gomocup.org/detail-information/) |
| Caro / Gomoku+ | Reference board uses **standard Caro** (exact five, not blocked by two opponent stones; edges are not opponent stones). Some Gomoku+ services allow overlines; never score those as this variant. | [Gomocup](https://gomocup.org/detail-information/), [example of a distinct service profile](https://en.boardgamearena.com/gamepanel?game=gomoku) |

For swap-family rules record initial person/seat and final stone color
separately. Swapping seats in two trials does not prove that both final
colors were played equally. Log opening alternatives, decisions, clocks,
rule version, and complete moves for replay.

## Taraguchi-10: action replay and handoff

`tools/taraguchi.py` implements the opening procedure in
[RenjuNet's step-by-step guide](https://www.renju.net/starting/). It accepts
a JSON array of `[seat,action]` and `[seat,action,data]` records via stdin:

```sh
printf '%s\n' '[["A","place",[7,7]],["B","swap"],["A","place",[8,7]]]' | python3 tools/taraguchi.py
python3 tests/test_taraguchi.py
```

A and B are permanent **people/engine seats**, not colors. For the next
placement, the incoming seat must record its `keep` or `swap` when offered
the option. A swap exchanges roles without recoloring any existing stone.
On move five the incoming black seat can instead send `offer10` with ten
points. The referee rejects repeated, occupied, out-of-bounds, or
symmetry-equivalent options using the shared colored-shape orbit checker.
Offering is an alternative to the fourth swap; it cannot be done *after*
that swap. An offer does not place ten stones. White must `select` one
choice, then `place` move six; there is no intervening swap on that branch.
Only on the single-fifth branch can the next seat swap after move five.
At move six the referee emits final colors and hands the six-stone board
to a **Renju** referee, black to play. It does not itself adjudicate the
rest of the game, communicate with Rapfi, or start any timed game.

Tests exercise all 32 keep/swap combinations on the single-fifth branch,
both branches, occupied points, all restricted radii, symmetry-rejected
offers, turn ownership, and preservation of state after invalid actions.
Do not score referee replays as competitive games.
