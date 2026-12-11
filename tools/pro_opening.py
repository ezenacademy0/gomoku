"""15×15 Pro/Long Pro placement referee, with exact-five terminal play.

    python3 tools/pro_opening.py pro < moves.json
    # moves.json: [[x, y, color], ...], x,y in 0..14, black=1, white=2.

This validates a replay; it does not claim an engine made the opening choices.
"""
import argparse
import json
import sys
from types import MappingProxyType

SIZE = 15
CENTER = 7
MIN_DISTANCE = {"pro": 3, "long-pro": 4}
AXES = ((1, 0), (0, 1), (1, 1), (1, -1))


class ProReferee:
    """Fresh-game state. Invalid placements raise ValueError without mutation."""
    def __init__(self, variant):
        if variant not in MIN_DISTANCE:
            raise ValueError("choose pro or long-pro")
        self.variant = variant
        self._board = {}
        self._history = []
        self.winner = None       # 1=black, 2=white, 0=full-board draw
        self.turn = 1            # None once terminal

    @property
    def board(self):
        return MappingProxyType(self._board)

    @property
    def history(self):
        return tuple(self._history)

    @property
    def done(self):
        return self.winner is not None

    def play(self, x, y, color):
        if self.done:
            raise ValueError("game already ended")
        if type(color) is not int or color != self.turn:
            raise ValueError("invalid color or wrong player to move")
        if (type(x) is not int or type(y) is not int or
                not (0 <= x < SIZE and 0 <= y < SIZE)):
            raise ValueError("coordinates must be integers in 0..14")
        if (x, y) in self._board:
            raise ValueError("occupied intersection")
        ply = len(self._history) + 1
        distance = max(abs(x - CENTER), abs(y - CENTER))
        if ply == 1 and distance:
            raise ValueError("first stone must be at center (7, 7)")
        if ply == 3 and distance < MIN_DISTANCE[self.variant]:
            raise ValueError("third stone inside restricted central square")
        self._board[x, y] = color
        self._history.append((x, y, color))
        for dx, dy in AXES:
            run = 1
            for side in (-1, 1):
                i = 1
                while self._board.get((x + dx*side*i, y + dy*side*i)) == color:
                    run += 1
                    i += 1
            if run == 5:
                self.winner = color
                break
        if not self.done and len(self._board) == SIZE*SIZE:
            self.winner = 0
        self.turn = None if self.done else 3-color


def replay(variant, moves):
    referee = ProReferee(variant)
    if not isinstance(moves, list):
        raise ValueError("expected an array of [x, y, color] moves")
    for i, move in enumerate(moves, start=1):
        if not isinstance(move, (tuple, list)) or len(move) != 3:
            raise ValueError(f"ply {i}: expected [x, y, color]")
        try:
            referee.play(*move)
        except ValueError as exc:
            raise ValueError(f"ply {i}: {exc}") from exc
    return referee


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=MIN_DISTANCE)
    args = parser.parse_args()
    try:
        game = replay(args.variant, json.load(sys.stdin))
    except ValueError as exc:
        parser.exit(2, f"invalid replay: {exc}\n")
    print(json.dumps({"variant": game.variant, "plies": len(game.history),
                      "done": game.done, "winner": game.winner, "turn": game.turn}))
