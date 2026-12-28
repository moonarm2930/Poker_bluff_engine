def _check(hole, board):
    if len(hole) != 2:
        raise ValueError("Need exactly 2 hole cards")
    if len(board) > 5:
        raise ValueError("A board has at most 5 cards")
    known = list(hole) + list(board)
    if len(set(known)) != len(known):
        raise ValueError("Duplicate card among hole cards and board")


def contains_straight(values):
    """True if the card values (2=0 ... A=12) contain five in a row. The ace can be
    low (A-2-3-4-5) or high (10-J-Q-K-A), but nothing wraps around (Q-K-A-2-3)."""
    present = set(values)
    if 12 in present:
        present.add(-1)                      # the ace as a low card
    return any(all(v in present for v in range(start, start + 5))
               for start in range(-1, 9))


def flush_draw(hole, board):
    """Exactly four cards of one suit, at least one of them in your hand.
    Only on the flop and the turn: on the river there is nothing left to come."""
    _check(hole, board)
    if len(board) not in (3, 4):
        return False
    cards = list(hole) + list(board)
    for suit in {c.suit for c in hole}:
        if sum(1 for c in cards if c.suit == suit) == 4:
            return True
    return False


def straight_outs(hole, board):
    """The card values that would complete a straight for you.

    A value only counts if it helps YOU: if the board alone would already make a
    straight with that card, everyone shares it and it is not an advantage."""
    _check(hole, board)
    if len(board) not in (3, 4):
        return []
    mine = {c.value for c in list(hole) + list(board)}
    shared = {c.value for c in board}
    if contains_straight(mine):
        return [] 
    return [v for v in range(13)
            if v not in mine
            and contains_straight(mine | {v})
            and not contains_straight(shared | {v})]


def straight_draw(hole, board):
    """'open_ended' (two or more completing ranks), 'gutshot' (one) or None.
    A one-ended draw such as A-2-3-4 also counts as 'gutshot': both have 4 outs."""
    outs = straight_outs(hole, board)
    if len(outs) >= 2:
        return "open_ended"
    if len(outs) == 1:
        return "gutshot"
    return None


def has_draw(hole, board):
    return flush_draw(hole, board) or straight_draw(hole, board) is not None


def describe_draw(hole, board):
    """Text for the screen and for tests, or None when there is no draw."""
    parts = []
    if flush_draw(hole, board):
        parts.append("flush draw")
    kind = straight_draw(hole, board)
    if kind == "open_ended":
        parts.append("open-ended straight draw")
    elif kind == "gutshot":
        parts.append("gutshot straight draw")
    return " + ".join(parts) if parts else None