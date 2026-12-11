"""Pure exact-five Swap2 negotiation; no transport, strength policy, or opening book.

The referee validates decisions made by each engine; it never chooses a color or a
stone on its behalf. Full game play follows under Standard/exact-five.
"""
from dataclasses import dataclass
import re

COORD = re.compile(r'[0-9]+,[0-9]+', re.ASCII)


class OpeningError(ValueError):
    """Illegal or malformed engine action. Caller records actor/phase and reason."""


@dataclass(frozen=True)
class Opening:
    stones: tuple  # chronological (x, y), black on odd-numbered placements
    black: str
    white: str
    events: tuple


def command_text(stones, rapfi=False):
    """Send to one engine initialized with INFO rule 1, not freestyle rule 6.

    The 250615 Rapfi build requires third relative-color fields via its BOARD
    reader. The first stone is black, and alternating labels reconstruct exact
    chronology. Player ownership is undecided at this stage. The public
    Gomocup protocol (and this project's engine) instead uses only x,y lines.
    """
    if len(stones) not in (0, 3, 5):
        raise ValueError('SWAP2BOARD input must have 0, 3 or 5 stones')
    coords = [f'{x},{y},{1+i%2}' if rapfi else f'{x},{y}'
              for i, (x, y) in enumerate(stones)]
    return '\n'.join(('SWAP2BOARD', *coords, 'DONE'))


def negotiate(ask, opener='candidate', board_size=15, *, opponent='rapfi'):
    """ask(player, immutable_stones) -> answer line; time each call externally.

    opener identifies the provisional first seat, NOT a guaranteed black player.
    The other player defaults to the opposite of 'candidate' and 'rapfi'. Use
    opponent to supply another unambiguous respondent ID.
    """
    if board_size < 5:
        raise ValueError('board too small')
    respondent = 'candidate' if opener == 'rapfi' and opponent == 'rapfi' else opponent
    if not opener or not respondent or opener == respondent:
        raise ValueError('distinct named players required')
    stones, events = [], []

    def request(actor, counts, allow_swap):
        response = ask(actor, tuple(stones))
        if not isinstance(response, str) or len(response) > 128:
            raise OpeningError(f'{actor} at {len(stones)} stones: invalid response')
        raw = response.strip()
        phase = len(stones)
        if allow_swap and raw == 'SWAP':
            events.append({'actor': actor, 'stones_before': phase, 'reply': raw})
            return None
        fields = raw.split()
        if len(fields) not in counts or not all(COORD.fullmatch(t) for t in fields):
            raise OpeningError(f'{actor} at {phase} stones: unexpected action {raw!r}')
        new = tuple(tuple(map(int, t.split(','))) for t in fields)
        if (any(not (0 <= c < board_size) for point in new for c in point)
                or len(set(new)) != len(new) or set(stones).intersection(new)):
            raise OpeningError(f'{actor} at {phase} stones: invalid or occupied coordinate')
        stones.extend(new)
        events.append({'actor': actor, 'stones_before': phase, 'reply': raw})
        return len(new)

    request(opener, (3,), False)
    count = request(respondent, (1, 2), True)
    if count is None:                  # respondent takes black; opener plays white next
        black, white = respondent, opener
    elif count == 1:                   # respondent played white's fourth stone
        black, white = opener, respondent
    else:                              # respondent offered W4/B5, opener decides
        count = request(opener, (1,), True)
        if count is None:              # opener takes black; respondent plays white next
            black, white = opener, respondent
        else:                          # opener played white's sixth stone
            black, white = respondent, opener
    return Opening(tuple(stones), black, white, tuple(events))
