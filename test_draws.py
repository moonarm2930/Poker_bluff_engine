import pathlib
import random
import pytest
import draws
from deck import Deck
from draws import (contains_straight, describe_draw, flush_draw, has_draw,
                   straight_draw, straight_outs)
from helper import hand


def cards(hole, board=""):
    return hand(hole), hand(board)


# ------------------------------------------------ contains_straight
@pytest.mark.parametrize("values", [
    [3, 4, 5, 6, 7],            # 5-9
    [8, 9, 10, 11, 12],         # 10-A
    [12, 0, 1, 2, 3],           # the wheel A-2-3-4-5
    [0, 1, 2, 3, 4, 12],        # more than five cards
    [3, 3, 4, 5, 6, 7],         # a repeated value does no harm
    [7, 3, 5, 4, 6],            # any order
])
def test_contains_straight_true(values):
    assert contains_straight(values) is True

@pytest.mark.parametrize("values", [
    [],
    [0, 1, 2, 3],               # four in a row
    [10, 11, 12, 0, 1],         # Q K A 2 3: no wrap-around
    [11, 12, 0, 1, 2],          # K A 2 3 4: no wrap-around
    [0, 1, 2, 3, 5],            # a gap
    [0, 2, 4, 6, 8],            # every other card
])
def test_contains_straight_false(values):
    assert contains_straight(values) is False

def test_contains_straight_does_not_change_its_input():
    values = [12, 0, 1, 2, 3]
    contains_straight(values)
    assert values == [12, 0, 1, 2, 3]


# ------------------------------------------------ flush_draw
@pytest.mark.parametrize("hole, board", [
    ("AS KS", "2S 7S 9D"),          # two in hand, two on the flop
    ("AS KD", "2S 7S 9S"),          # one in hand, three on the flop
    ("AS KS", "2S 7S 9D JC"),       # on the turn
    ("AH 3H", "5H KH 2C"),          # hearts
])
def test_flush_draw_true(hole, board):
    assert flush_draw(*cards(hole, board)) is True

@pytest.mark.parametrize("hole, board", [
    ("AS KS", "2S 7S 9S"),          # already a flush (five suited cards)
    ("AD KD", "2S 7S 9S JS"),       # four spades, but all on the board
    ("AS KS", "2S 7D 9C"),          # only three
    ("AS KD", "2S 7S 9C"),          # only three
    ("AS KS", "2S 7S 9D 3C 4H"),    # the river: nothing left to come
    ("AS KS", ""),                  # pre-flop
    ("AS KD", "2H 7C 9D"),          # rainbow
])
def test_flush_draw_false(hole, board):
    assert flush_draw(*cards(hole, board)) is False


# ------------------------------------------------ straight_outs / straight_draw
@pytest.mark.parametrize("hole, board, outs, kind", [
    ("8S 9D", "6C 7H KS", [3, 8], "open_ended"),        # a 5 or a 10
    ("10S JD", "QC KH 2S", [7, 12], "open_ended"),      # a 9 or an ace
    ("8S 9D", "6C 7H 7S", [3, 8], "open_ended"),        # a paired board changes nothing
    ("4S 5D", "7C 8H KS", [4], "gutshot"),              # only a 6
    ("AS 2D", "3C 4H KS", [3], "gutshot"),              # only a 5 (wheel draw)
    ("KS QD", "JC AH 2S", [8], "gutshot"),              # only a 10 (broadway draw)
    ("8S 9D", "6C 7H KS 2D", [3, 8], "open_ended"),     # on the turn
])
def test_straight_draws(hole, board, outs, kind):
    h, b = cards(hole, board)
    assert straight_outs(h, b) == outs
    assert straight_draw(h, b) == kind

@pytest.mark.parametrize("hole, board", [
    ("5S 6D", "7C 8H 9S"),          # a straight already made
    ("KS KD", "2C 7H 9S"),          # a pair is not a draw
    ("QS KD", "2C 3H 4S"),          # needs two more cards
    ("2C KD", "5S 6D 7H 8C"),       # the straight draw is on the board: shared
    ("8S 9D", "6C 7H KS 2D 3C"),    # the river
    ("8S 9D", ""),                  # pre-flop
])
def test_no_straight_draw(hole, board):
    h, b = cards(hole, board)
    assert straight_outs(h, b) == []
    assert straight_draw(h, b) is None


# ------------------------------------------------ has_draw / describe_draw
def test_has_draw():
    assert has_draw(*cards("AS KS", "2S 7S 9D")) is True        # flush draw
    assert has_draw(*cards("4S 5D", "7C 8H KS")) is True        # gutshot
    assert has_draw(*cards("KS KD", "2C 7H 9S")) is False

@pytest.mark.parametrize("hole, board, expected", [
    ("AS KS", "2S 7S 9D", "flush draw"),
    ("4S 5D", "7C 8H KS", "gutshot straight draw"),
    ("8S 9D", "6C 7H KS", "open-ended straight draw"),
    ("8S 9S", "6S 7S KD", "flush draw + open-ended straight draw"),
    ("4S 5S", "7S 8D KS", "flush draw + gutshot straight draw"),
    ("KS KD", "2C 7H 9S", None),
    ("AS KS", "", None),
])
def test_describe_draw(hole, board, expected):
    assert describe_draw(*cards(hole, board)) == expected


# ------------------------------------------------ input checks
def test_wrong_number_of_hole_cards_raises():
    with pytest.raises(ValueError):
        flush_draw(hand("AS"), [])
    with pytest.raises(ValueError):
        straight_outs(hand("AS KS 2D"), [])

def test_a_board_of_six_raises():
    with pytest.raises(ValueError):
        flush_draw(hand("AS KS"), hand("2S 7S 9D JC 3H 4D"))

def test_duplicate_cards_raise():
    with pytest.raises(ValueError):
        flush_draw(hand("AS AS"), [])
    with pytest.raises(ValueError):
        straight_outs(hand("AS KS"), hand("AS 7S 9D"))


# ------------------------------------------------ properties over random situations
def test_random_boards_never_break_the_rules():
    rng = random.Random(3)
    deck = Deck().cards
    for _ in range(300):
        board_size = rng.choice([0, 3, 4, 5])
        picked = rng.sample(deck, 2 + board_size)
        hole, board = picked[:2], picked[2:]
        outs = straight_outs(hole, board)
        held = {c.value for c in picked}
        assert outs == sorted(outs)
        assert all(0 <= v <= 12 and v not in held for v in outs)
        if board_size in (0, 5):
            assert outs == [] and not has_draw(hole, board)


# ------------------------------------------------ the information boundary
def test_draws_never_touches_the_engine():
    source = pathlib.Path(draws.__file__).read_text(encoding="utf-8")
    assert "import engine" not in source and "from engine" not in source