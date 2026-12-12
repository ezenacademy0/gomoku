"""Taraguchi-10 opening referee. See docs/renju-negotiation.md for procedure and scope."""
import argparse
import json
import sys
from types import MappingProxyType

if __package__:
    from .renju_openings import fifth_orbit_key
else:
    from renju_openings import fifth_orbit_key


def point(value):
    if (not isinstance(value, (list,tuple)) or len(value) != 2 or
            any(type(v) is not int or not 0 <= v < 15 for v in value)):
        raise ValueError("a point must have two integers in 0..14")
    return tuple(value)


class Taraguchi10:
    """Seat A begins as provisional black. Stop after move six (Renju handoff).

    Coordinate system is zero-based. Stones never change color when seats
    swap. Events are legal by choice of the *person*, not by a color-only ID.
    A phase named 'decision' requires an explicit 'keep' or 'swap'; if four
    stones are present the current black seat can instead offer ten points.
    """
    def __init__(self):
        self.black, self.white = "A", "B"
        self.phase = "place"
        self._board = {}
        self._moves = []
        self._log = []
        self._offers = ()

    @property
    def board(self):
        return MappingProxyType(self._board)

    @property
    def moves(self):
        return tuple(self._moves)     # confirmed (x,y,color) in order

    @property
    def log(self):
        return tuple(self._log)       # seat, action, data, black seat after event

    @property
    def offers(self):
        return self._offers

    @property
    def final_colors(self):
        # Deliberately issue a handoff only with six stones on the board.
        return {1:self.black, 2:self.white} if self.phase == "done" else None

    @property
    def actor(self):
        if self.phase == "done":
            return None
        if self.phase == "select":
            return self.white
        return self.black if len(self._moves) % 2 == 0 else self.white

    def apply(self, seat, action, data=None):
        """Validate one action atomically. A rejection never edits the board."""
        if self.phase == "done":
            raise ValueError("opening already complete")
        if seat != self.actor:
            raise ValueError(f"expected seat {self.actor}")
        if self.phase == "decision":
            if len(self._moves) == 4 and action == "offer10":
                if not isinstance(data, (list,tuple)) or len(data) != 10:
                    raise ValueError("must offer exactly ten fifth alternatives")
                items = tuple(point(p) for p in data)
                if len(set(items)) != 10 or any(p in self._board for p in items):
                    raise ValueError("all choices must be distinct empty points")
                b = tuple(p for p,c in self._board.items() if c == 1)
                w = tuple(p for p,c in self._board.items() if c == 2)
                if len({fifth_orbit_key(b,w,p) for p in items}) != 10:
                    raise ValueError("symmetry-equivalent fifth options are not allowed")
                self._offers = items
                self.phase = "select"
                data = items
            else:
                if action not in ("keep","swap") or data is not None:
                    raise ValueError("expected an explicit keep or swap")
                if action == "swap":
                    self.black, self.white = self.white, self.black
                self.phase = "place"
        elif self.phase == "select":
            if action != "select":
                raise ValueError("must select one offered fifth point; no swap")
            p = point(data)
            if p not in self._offers:
                raise ValueError("fifth must be one of the ten offered points")
            self._board[p] = 1
            self._moves.append((*p,1))
            self._offers = ()
            self.phase = "place"     # White chooses, and then plays move six
            data = p
        else:
            if action != "place":
                raise ValueError("expected a placement")
            p = point(data)
            n = len(self._moves)
            if p in self._board or (n < 5 and max(abs(i-7) for i in p) > n):
                raise ValueError("occupied or outside the current opening square")
            c = 1 if n%2 == 0 else 2
            self._board[p] = c
            self._moves.append((*p,c))
            self.phase = "done" if len(self._moves) == 6 else "decision"
            data = p
        self._log.append((seat, action, data, self.black))


def replay(events):
    """Replay a JSON list of [seat,action] or [seat,action,data]."""
    state = Taraguchi10()
    if not isinstance(events,list):
        raise ValueError("expected an event list")
    for i,e in enumerate(events,1):
        if not isinstance(e,(tuple,list)) or len(e) not in (2,3):
            raise ValueError(f"invalid event {i}")
        try:
            state.apply(*e)
        except ValueError as exc:
            raise ValueError(f"event {i}: {exc}") from exc
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        ref = replay(json.load(sys.stdin))
    except ValueError as exc:
        parser.exit(2, f"invalid replay: {exc}\n")
    print(json.dumps({"phase":ref.phase,"actor":ref.actor,"moves":ref.moves,
                      "offers":ref.offers,"final_colors":ref.final_colors}))
