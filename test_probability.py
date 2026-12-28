from  probability import win_probability,deal_one
import pytest
from helper import hand
import random
from deck import Deck
import random
import pytest
def wp(hole, board="", opponents=1, sims=1000, seed=1):
    """Shortcut: strings in, a seeded win probability out."""
    return win_probability(hand(hole), hand(board), opponents, sims, random.Random(seed))

def unseen_without(known):
    known = hand(known)
    return [c for c in Deck().cards if c not in known]


# ------------------------------------------------ known poker odds
def test_aces_against_one_opponent():
    assert 0.80 < wp("AS AD", "", 1, 2000) < 0.90

def test_seven_two_against_one_opponent():
    assert 0.30 < wp("7D 2C", "", 1, 2000) < 0.40

def test_strong_hand_beats_weak_hand():
    assert wp("AS AD", "", 2, 800) > wp("7D 2C", "", 2, 800) + 0.2

def test_more_opponents_means_lower_probability():
    a = wp("AS KD", "", 1, 800)
    b = wp("AS KD", "", 3, 800)
    c = wp("AS KD", "", 5, 800)
    assert a > b > c

def test_overpair_on_a_dry_flop_is_strong():
    assert wp("AS AD", "2C 7H 9D", 1, 1000) > 0.80

def test_two_pair_on_the_flop_is_strong():
    assert wp("7D 2H", "7S 2D 9C", 1, 1000) > 0.75


# ------------------------------------------------ exact answers (no tolerance needed)
def test_nuts_on_a_full_board_always_wins():
    assert wp("10S JS", "QS KS AS 2D 3C", 3, 200) == 1.0

@pytest.mark.parametrize("opponents", [1, 2, 3, 4])
def test_board_plays_is_a_shared_pot_not_a_win(opponents):
    # royal flush on the board: everyone ties, so the share is 1 / (players)
    result = wp("2C 3D", "10S JS QS KS AS", opponents, 100)
    assert result == pytest.approx(1 / (opponents + 1))


# ------------------------------------------------ properties of the result
@pytest.mark.parametrize("board", ["", "2C 7H 9D", "2C 7H 9D JS", "2C 7H 9D JS KH"])
def test_result_is_a_probability_on_every_street(board):
    assert 0.0 <= wp("AS AD", board, 2, 100) <= 1.0

def test_same_seed_same_result():
    assert wp("AS AD", "", 2, 200, seed=7) == wp("AS AD", "", 2, 200, seed=7)

def test_works_without_an_rng():
    result = win_probability(hand("AS AD"), [], 1, 50)
    assert 0.0 <= result <= 1.0

def test_global_random_state_is_untouched():
    random.seed(1)
    expected = random.random()
    random.seed(1)
    win_probability(hand("AS AD"), [], 1, 50, random.Random(5))
    assert random.random() == expected

def test_inputs_are_not_modified():
    hole, board = hand("AS AD"), hand("2C 7H 9D")
    hole_copy, board_copy = list(hole), list(board)
    win_probability(hole, board, 2, 50, random.Random(1))
    assert hole == hole_copy
    assert board == board_copy


# ------------------------------------------------ validation
@pytest.mark.parametrize("hole, board, opponents, sims", [
    ("AS AS", "", 1, 10),             # duplicate hole cards
    ("AS AD", "AS 2D 3H", 1, 10),     # a card appears in both
    ("AS", "", 1, 10),                # one hole card
    ("AS AD KH", "", 1, 10),          # three hole cards
    ("AS AD", "2C", 1, 10),           # board of 1
    ("AS AD", "2C 3C", 1, 10),        # board of 2
    ("AS AD", "2C 3C 4C 5C 6C 7C", 1, 10),   # board of 6
    ("AS AD", "", 0, 10),             # no opponents
    ("AS AD", "", -1, 10),            # negative opponents
    ("AS AD", "", 1, 0),              # no simulations
    ("AS AD", "", 23, 10),            # more opponents than cards left
])
def test_invalid_input_raises(hole, board, opponents, sims):
    with pytest.raises(ValueError):
        win_probability(hand(hole), hand(board), opponents, sims)

def test_the_most_opponents_that_fit_still_work():
    assert 0.0 <= win_probability(hand("AS AD"), [], 22, 5, random.Random(1)) <= 1.0


# ------------------------------------------------ deal_one
def test_deal_one_shapes():
    extra, opps = deal_one(unseen_without("AS AD 2C 3C 4C"), 2, 3, random.Random(1))
    assert len(extra) == 2
    assert len(opps) == 3
    assert all(len(h) == 2 for h in opps)

def test_deal_one_with_an_empty_board():
    extra, opps = deal_one(unseen_without("AS AD"), 5, 2, random.Random(1))
    assert len(extra) == 5
    assert [len(h) for h in opps] == [2, 2]

def test_deal_one_with_a_full_board():
    extra, opps = deal_one(unseen_without("AS AD"), 0, 2, random.Random(1))
    assert extra == []
    assert len(opps) == 2

def test_deal_one_never_repeats_or_deals_known_cards():
    known = hand("AS AD 2C 3C 4C")
    unseen = unseen_without("AS AD 2C 3C 4C")
    for seed in range(100):
        extra, opps = deal_one(unseen, 2, 3, random.Random(seed))
        dealt = extra + [c for h in opps for c in h]
        assert len(dealt) == len(set(dealt)) == 8
        assert not any(c in known for c in dealt)

def test_deal_one_only_uses_unseen_cards():
    unseen = unseen_without("AS AD 2C 3C 4C")
    extra, opps = deal_one(unseen, 2, 3, random.Random(1))
    assert all(c in unseen for c in extra + [c for h in opps for c in h])

def test_deal_one_does_not_modify_unseen():
    unseen = unseen_without("AS AD")
    before = list(unseen)
    deal_one(unseen, 3, 2, random.Random(1))
    assert unseen == before

def test_deal_one_same_seed_same_deal():
    unseen = unseen_without("AS AD")
    assert deal_one(unseen, 3, 2, random.Random(4)) == deal_one(unseen, 3, 2, random.Random(4))

def test_deal_one_different_seeds_differ():
    unseen = unseen_without("AS AD")
    deals = {str(deal_one(unseen, 3, 2, random.Random(s))) for s in range(10)}
    assert len(deals) > 1

def test_deal_one_with_too_few_cards_raises():
    with pytest.raises(ValueError):
        deal_one(unseen_without("AS AD")[:3], 5, 2, random.Random(1))
def test_deal_one_shapes():
    unseen = [c for c in Deck().cards if c not in hand("AS AD 2C 3C 4C")]
    extra, opps = deal_one(unseen, 2, 3, random.Random(1))
    assert len(extra) == 2
    assert len(opps) == 3
    assert all(len(h) == 2 for h in opps)
def test_same_seed_same_result():
    a = win_probability(hand("AS AD"), [], 2, 200, random.Random(7))
    b = win_probability(hand("AS AD"), [], 2, 200, random.Random(7))
    assert a == b

def test_validation():
    with pytest.raises(ValueError):
        win_probability(hand("AS AS"), [], 1, 10)          # duplicate hole cards
    with pytest.raises(ValueError):
        win_probability(hand("AS AD"), hand("AS 2D 3H"), 1, 10)   # overlap with board
    with pytest.raises(ValueError):
        win_probability(hand("AS"), [], 1, 10)             # one hole card
    with pytest.raises(ValueError):
        win_probability(hand("AS AD"), hand("2C 3C"), 1, 10)      # board of 2
    with pytest.raises(ValueError):
        win_probability(hand("AS AD"), [], 0, 10)          # no opponents

def test_deal_one_never_repeats_known_cards():
    known = hand("AS AD 2C 3C 4C")
    unseen = [c for c in Deck().cards if c not in known]
    extra, opps = deal_one(unseen, 2, 3, random.Random(1))
    dealt = extra + [c for h in opps for c in h]
    assert len(dealt) == len(set(dealt))
    assert not any(c in known for c in dealt)
def test_deal_one_full_board():
    unseen = [c for c in Deck().cards if c not in hand("AS AD")]
    extra, opps = deal_one(unseen, 0, 2, random.Random(1))
    assert extra == []
    assert len(opps) == 2