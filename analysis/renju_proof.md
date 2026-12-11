# Renju-only positive tactical proof prototype

**Scope.** Checked independently and integrated only for ordinary placement in the candidate, not a game result or
a passed Renju qualification. This code does not reuse the Freestyle/Standard
bitset solver. Two public entries in `src/renju_proof.hpp`:

- `replay(board, attacker, certificate, deadline, ordinary)` verifies the
  supplied sequence of **attacker moves** from the original position. True
  means a forced on-board win under the ordinary-placement contract.
- `find(board, attacker, steps, deadline, ordinary)` proposes and then
  independently replays a forcing line of up to 1–6 attacker placements.
  Empty means unknown, never safe or lost. Missing a defensive or quiet
  tactical idea is possible; this is not a complete search.

The caller must have settled opening choices/final colors and know it is an
ordinary turn in a valid **nonterminal** 15×15 Renju game. The public API
rejects other variants, nonordinary turns, invalid colors/size/points,
missing black center, pre-existing five/overline, and wrong stone parity.
Parity rejects some legal passed-turn histories conservatively. This helper
does not reconstruct history or arbitrate unclaimed fouls, pass sequences,
clocks, exchanges, proposals, or winning claims. Sources:
[RIF Renju rules, §§3, 5, 9, 12](https://www.renju.net/rifrules/).

## Why the proof is sound under its contract

1. Require the attacker's move to be legal, even if the move appears to make
   several threats. Immediately legal wins take priority. White wins with at
   least five; black requires an exact five, which outranks simultaneous
   overline, double-four and double-three. Black threes must have legal
   recursive extensions, not only a line shape.
2. Otherwise inspect the whole board. If the defender has **any** legal
   immediate win, decline, even when it lies on the apparent mandatory block.
   Record the attacker's distinct points that make legal terminal wins.
3. One placement cannot occupy two different winning endpoints. A defender
   move on another empty point cannot destroy a contiguous set of attacker
   stones; for black an exact five stays legal even if other axes foul. For
   white >=5 stays a win. A pass also leaves the win available. Hence two
   endpoints prove a win, while zero endpoints provide no forcing certificate.
4. With exactly one endpoint, classify the **defender's move on that square**
   on the post-attack board. A forbidden black placement cannot refute a win.
   A legal nonwinning block must be placed; repeat from that exact position.
   A legal winning block/counter was already rejected by step 2. No shortcut
   about black legality is taken. Reject a certificate ending on a still-legal
   mandatory defense, or continuing after an already terminal proof.
5. `renju_budget.hpp` exposes `legal_before`, a tri-state variant of the
   existing judge. If the deadline expires, including inside recursive
   double-three adjudication, propagate *unknown*, never *illegal*. The
   ordinary `Board::legal` still calls the same implementation without a
   deadline. Exceptions unwind a private board copy; neither caller board
   nor another search is mutated. Finder budget is at most 5 ms even if
   given a later deadline. Clock checks at each recursive adjudication and
   each grid row bound cooperative work; this cannot guarantee OS scheduling
   latency, so tournament hard deadlines still need a host watchdog.

## Independent differential check

The 24 fixed cases compare the C++ verifier with the independent Python
coordinate-set RIF judge. For each supplied positive witness, Python
**enumerates all legal defender placements** after every forcing attack; on
each resulting board it asks the independent judge whether an immediate win
survives, or follows the sole critical block. Other cases also test
pre-existing defender wins, forbidden black attack/block, an allowed fake
three (including a recursively forbidden extension), exact-five precedence, absent threat, truncation/trailing stones,
expiry, and unsettled opening. Other API guards are in
`tests/renju_proof_guards.cpp`.

Two hand-constructed examples are demonstrably reachable: the test validates
their first six stones via explicit classic RIF opening seats, distinct fifth
offers and selection, then replays each placement against the independent
Renju judge. Black's 11th move (9,7) forces (10,7), then (9,6) creates two
distinct winning ends. White's 12th move (11,7) forces (12,7), followed by
(11,6) for a two-ended win. All 426 and 424 defensive placements across
the two respective forcing states were checked. The finder independently
returns those two-step lines. All coordinates are zero-based (x,y). This
does not benchmark an opponent's opening or playing strength.

## Reproduce in this directory (C++17, Python 3.9+)

```sh
c++ -std=c++17 -O2 -Isrc tests/renju_proof_probe.cpp src/board.cpp -o /tmp/renju-proof
python3 tests/test_renju_proof.py /tmp/renju-proof
c++ -std=c++17 -O2 -Isrc tests/renju_proof_guards.cpp src/board.cpp -o /tmp/renju-guards
/tmp/renju-guards
```

`analysis/renju_proof_report.json` records each result. Elapsed microseconds
are descriptive and may vary. The copies of `gomoku.hpp`,
`renju_referee.py`, and `renju_openings.py` are unchanged project files.

Production integration runs only during an ordinary 15×15 Renju placement after at least six stones, with at least 40ms left. It uses up to 5ms within the existing search deadline; it does not decide colors, openings or offers. The combined production binary SHA-256 `29a5e9a2ad8f91899d86cf6851d26b8e017f0b23ae5e1f060e046483268e4e9d` also includes the separately verified Caro fix. On two legally reachable histories and their 90° rotations, the earlier candidate and the new one returned identical verified moves. These four related fixtures demonstrate correct proof handling, not a search-strength gain. See [the explicit 500ms placement diagnostic](../docs/renju-placement-diagnostic.md) for the rules and scoring boundary.
