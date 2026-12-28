import random
from collections import Counter
from itertools import combinations
from math import sqrt

import pytest

from deck import Deck
from helper import hand
from evaluator import (best_hand, evaluate_5, group_values, straight_high, is_flush,
                       describe_hand, STRAIGHT_FLUSH, FOUR_OF_A_KIND, FULL_HOUSE, FLUSH,
                       STRAIGHT, THREE_OF_A_KIND, TWO_PAIR, ONE_PAIR, HIGH_CARD)

RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
NAMES = ["Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
         "Ten", "Jack", "Queen", "King", "Ace"]
PLURALS = ["Twos", "Threes", "Fours", "Fives", "Sixes", "Sevens", "Eights", "Nines",
           "Tens", "Jacks", "Queens", "Kings", "Aces"]


def score(text):
    return evaluate_5(hand(text))

def best(text):
    return best_hand(hand(text))


# ------------------------------------------------ the hand() helper
def test_hand_parses_cards():
    cards = hand("AS 10H")
    assert len(cards) == 2
    assert (cards[0].rank, cards[0].suit) == ("A", "spade")
    assert (cards[1].rank, cards[1].suit) == ("10", "heart")

def test_hand_ignores_case_and_extra_spaces():
    assert [str(c) for c in hand("  as   10h ")] == ["A♠", "10♥"]

def test_hand_bad_suit_raises():
    with pytest.raises(KeyError):
        hand("AX")

def test_hand_bad_rank_raises():
    with pytest.raises(ValueError):
        hand("1S")

def test_hand_empty_text_is_no_cards():
    assert hand("") == []


# ------------------------------------------------ group_values
@pytest.mark.parametrize("values, counts, ordered", [
    ([11, 11, 7, 7, 7], [3, 2], [7, 11]),            # K K 9 9 9  full house
    ([10, 10, 2, 2, 12], [2, 2, 1], [10, 2, 12]),    # Q Q 4 4 A  two pair
    ([7, 7, 7, 7, 0], [4, 1], [7, 0]),               # 9 9 9 9 2  four of a kind
    ([10, 10, 10, 3, 0], [3, 1, 1], [10, 3, 0]),     # Q Q Q 5 2  three of a kind
    ([12, 12, 3, 2, 0], [2, 1, 1, 1], [12, 3, 2, 0]),  # A A 5 4 2  one pair
    ([12, 10, 8, 5, 3], [1, 1, 1, 1, 1], [12, 10, 8, 5, 3]),  # no pairs
    ([11, 2, 12, 2, 11], [2, 2, 1], [11, 2, 12]),    # unordered input, same answer
])
def test_group_values(values, counts, ordered):
    assert group_values(values) == (counts, ordered)


# ------------------------------------------------ straight_high
@pytest.mark.parametrize("values, high", [
    ([3, 4, 5, 6, 7], 7),        # 5-9
    ([8, 9, 10, 11, 12], 12),    # 10-A
    ([0, 1, 2, 3, 4], 4),        # 2-6
    ([12, 0, 1, 2, 3], 3),       # the wheel A-2-3-4-5: high card is the five
    ([7, 3, 5, 4, 6], 7),        # order does not matter
])
def test_straight_high_finds_straights(values, high):
    assert straight_high(values) == high

@pytest.mark.parametrize("values", [
    [10, 11, 12, 0, 1],          # Q K A 2 3: no wrap-around
    [11, 12, 0, 1, 2],           # K A 2 3 4: no wrap-around
    [3, 3, 4, 5, 6],             # a pair
    [0, 1, 2, 3, 5],             # a gap
    [0, 1, 2, 3],                # four cards
])
def test_straight_high_rejects_non_straights(values):
    assert straight_high(values) is None

def test_straight_high_wheel_loses_to_six_high():
    assert straight_high([12, 0, 1, 2, 3]) < straight_high([0, 1, 2, 3, 4])


# ------------------------------------------------ is_flush
def test_is_flush_true():
    assert is_flush(["heart"] * 5) is True

def test_is_flush_false():
    assert is_flush(["heart", "heart", "heart", "heart", "spade"]) is False

def test_is_flush_one_odd_suit_in_any_position():
    for i in range(5):
        suits = ["club"] * 5
        suits[i] = "diamond"
        assert is_flush(suits) is False


# ------------------------------------------------ evaluate_5: input checks
@pytest.mark.parametrize("text", ["", "AS", "AS KD 9H 5C", "AS KD 9H 5C 3S 2D"])
def test_wrong_number_of_cards_raises(text):
    with pytest.raises(ValueError):
        score(text)

def test_duplicate_card_raises():
    with pytest.raises(ValueError):
        score("AS AS 9H 5C 3S")

def test_same_rank_different_suit_is_allowed():
    assert score("AS AD 9H 5C 3S")[0] == ONE_PAIR

def test_result_is_a_comparable_tuple():
    result = score("AS KD 9H 5C 3S")
    assert isinstance(result, tuple) and len(result) == 2
    assert isinstance(result[0], int) and isinstance(result[1], tuple)
    assert hash(result) == hash(score("AH KC 9D 5S 3D"))


# ------------------------------------------------ evaluate_5: every category, exact score
CATEGORY_CASES = [
    ("5H 6H 7H 8H 9H", (STRAIGHT_FLUSH, (7,))),
    ("9S 9D 9H 9C 2S", (FOUR_OF_A_KIND, (7, 0))),
    ("KS KD 9H 9C 9S", (FULL_HOUSE, (7, 11))),
    ("2H 7H 9H JH KH", (FLUSH, (11, 9, 7, 5, 0))),
    ("5S 6D 7H 8C 9S", (STRAIGHT, (7,))),
    ("QS QD QH 5C 2S", (THREE_OF_A_KIND, (10, 3, 0))),
    ("QS QD 4H 4C AS", (TWO_PAIR, (10, 2, 12))),
    ("AS AD 5H 4C 2S", (ONE_PAIR, (12, 3, 2, 0))),
    ("AS JD 8H 5C 2S", (HIGH_CARD, (12, 9, 6, 3, 0))),
]

@pytest.mark.parametrize("text, expected", CATEGORY_CASES)
def test_each_category(text, expected):
    assert score(text) == expected

def test_royal_flush():
    assert score("10S JS QS KS AS") == (STRAIGHT_FLUSH, (12,))

def test_wheel_straight_flush():
    assert score("AS 2S 3S 4S 5S") == (STRAIGHT_FLUSH, (3,))

def test_wheel_is_a_straight_with_the_five_high():
    assert score("AS 2D 3H 4C 5S") == (STRAIGHT, (3,))

@pytest.mark.parametrize("text, expected", [
    ("2H 7H 9H JH KS", (HIGH_CARD, (11, 9, 7, 5, 0))),     # four to a flush
    ("5S 6D 7H 8C 10S", (HIGH_CARD, (8, 6, 5, 4, 3))),     # four to a straight
    ("AS 2D 3H 4C 6S", (HIGH_CARD, (12, 4, 2, 1, 0))),     # wheel with a six
    ("QS KD AH 2C 3S", (HIGH_CARD, (12, 11, 10, 1, 0))),   # no wrap-around
    ("5S 5D 6H 7C 8S", (ONE_PAIR, (3, 6, 5, 4))),          # pair inside a run
])
def test_near_misses_are_not_promoted(text, expected):
    assert score(text) == expected

@pytest.mark.parametrize("text, _expected", CATEGORY_CASES)
def test_card_order_does_not_change_the_score(text, _expected):
    cards = hand(text)
    rng = random.Random(1)
    for _ in range(10):
        rng.shuffle(cards)
        assert evaluate_5(cards) == score(text)


# ------------------------------------------------ evaluate_5: ordering inside a category
BETTER_THAN = [
    ("AS AD 5H 4C 2S", "KS KD QH JC 9S"),     # higher pair
    ("AS AD KH 4C 2S", "AH AC QH 4D 2D"),     # same pair, better kicker
    ("AS AD KH QC 3S", "AH AC KD QD 2S"),     # same pair, last kicker decides
    ("KS KD 2H 2C AS", "QS QD JH JC AS"),     # two pair: high pair first
    ("KS KD QH QC 2S", "KH KC JD JS AS"),     # two pair: then the second pair
    ("KS KD QH QC AS", "KH KC QD QS JS"),     # two pair: then the kicker
    ("QS QD QH 5C 2S", "JS JD JH AC KS"),     # trips rank beats kickers
    ("QS QD QH AC 2S", "QS QD QC KH 2D"),     # same trips, better kicker
    ("6S 7D 8H 9C 10S", "5S 6D 7H 8C 9S"),    # higher straight
    ("10S JD QH KC AS", "9S 10D JH QC KS"),   # ace-high straight
    ("2S 3D 4H 5C 6S", "AS 2D 3H 4C 5S"),     # wheel loses to six-high
    ("AH 7H 5H 3H 2H", "KH QH JH 9H 7H"),     # flush: top card
    ("AH KH 9H 5H 3H", "AD KD 9D 5D 2D"),     # flush: last card
    ("4S 4D 4H 2C 2S", "3S 3D 3H AC AS"),     # full house: trips rank first
    ("3S 3D 3H KC KS", "3S 3D 3H QC QS"),     # full house: then the pair
    ("9S 9D 9H 9C 2S", "8S 8D 8H 8C AS"),     # quads rank beats kicker
    ("9S 9D 9H 9C AS", "9S 9D 9H 9C 2S"),     # same quads, better kicker
    ("6H 7H 8H 9H 10H", "5H 6H 7H 8H 9H"),    # higher straight flush
    ("2H 3H 4H 5H 6H", "AS 2S 3S 4S 5S"),     # wheel straight flush is the lowest
    ("AS 9D 7H 5C 3S", "KS QD JH 9C 7S"),     # high card: ace beats king
    ("AS KD QH JC 9S", "AH KC QD JS 8S"),     # high card: last card decides
]

@pytest.mark.parametrize("better, worse", BETTER_THAN)
def test_better_hand_scores_higher(better, worse):
    assert score(better) > score(worse)
    assert score(worse) < score(better)
    assert score(better) != score(worse)


# ------------------------------------------------ evaluate_5: ordering across categories
def test_category_chain():
    chain = [
        "5H 6H 7H 8H 9H",   # straight flush
        "9S 9D 9H 9C 2S",   # four of a kind
        "KS KD 9H 9C 9S",   # full house
        "2H 7H 9H JH KH",   # flush
        "5S 6D 7H 8C 9S",   # straight
        "QS QD QH 5C 2S",   # three of a kind
        "QS QD 4H 4C AS",   # two pair
        "AS AD 5H 4C 2S",   # one pair
        "AS JD 8H 5C 2S",   # high card
    ]
    scores = [score(text) for text in chain]
    assert scores == sorted(scores, reverse=True)
    assert len(set(scores)) == 9

@pytest.mark.parametrize("weakest, strongest_below", [
    ("AS 2S 3S 4S 5S", "AH AD AS AC KS"),      # weakest straight flush > best four of a kind
    ("2S 2D 2H 2C 3S", "AS AD AH KC KS"),      # weakest quads > best full house
    ("2S 2D 2H 3C 3S", "AH KH QH JH 9H"),      # weakest full house > best flush
    ("7H 5H 4H 3H 2H", "10S JD QH KC AS"),     # weakest flush > best straight
    ("AS 2D 3H 4C 5S", "AS AD AH KC QS"),      # weakest straight > best trips
    ("2S 2D 2H 4C 3S", "AS AD KH KC QS"),      # weakest trips > best two pair
    ("3S 3D 2H 2C 4S", "AS AD KH QC JS"),      # weakest two pair > best pair
    ("2S 2D 3H 4C 5S", "AS KD QH JC 9S"),      # weakest pair > best high card
])
def test_the_weakest_of_a_category_beats_the_strongest_below(weakest, strongest_below):
    assert score(weakest) > score(strongest_below)


# ------------------------------------------------ evaluate_5: ties
@pytest.mark.parametrize("a, b", [
    ("AS KD 9H 5C 3S", "AH KC 9D 5S 3D"),      # high card
    ("AH KH 9H 5H 3H", "AS KS 9S 5S 3S"),      # flush in different suits
    ("5S 6D 7H 8C 9S", "5H 6C 7D 8S 9H"),      # straight
    ("KS KD 9H 9C 9S", "KH KC 9D 9S 9H"),      # full house
])
def test_same_ranks_different_suits_tie(a, b):
    assert score(a) == score(b)


# ------------------------------------------------ best_hand: input checks
@pytest.mark.parametrize("text", ["", "AS KD 9H 5C", "AS KD 9H 5C 3S 2D 4H 6C"])
def test_best_hand_wrong_size_raises(text):
    with pytest.raises(ValueError):
        best(text)

@pytest.mark.parametrize("text", ["AS AS 9H 5C 3S", "AS KD 9H 5C 3S 2D AS"])
def test_best_hand_duplicate_raises(text):
    with pytest.raises(ValueError):
        best(text)

@pytest.mark.parametrize("text", [t for t, _ in CATEGORY_CASES])
def test_best_hand_with_five_cards_matches_evaluate_5(text):
    assert best(text) == score(text)

def test_best_hand_accepts_six_and_seven_cards():
    assert best("AS AD 5H 4C 2S 9D") == (ONE_PAIR, (12, 7, 3, 2))
    assert best("AS KD 9H 5C 3S 2D 4H")[0] == HIGH_CARD or best("AS KD 9H 5C 3S 2D 4H")[0] > HIGH_CARD


# ------------------------------------------------ best_hand: the awkward seven-card cases
def test_the_board_plays_and_everyone_ties():
    board = "5S 6D 7H 8C 9S"
    scores = {best(f"{holes} {board}") for holes in ("2D 2H", "3C 3D", "KS KD")}
    assert scores == {(STRAIGHT, (7,))}

def test_a_high_card_board_ties_too():
    a = best("2C 3D AS KD QH JC 9S")
    b = best("8C 4D AS KD QH JC 9S")
    assert a == b == (HIGH_CARD, (12, 11, 10, 9, 7))

def test_three_pairs_use_the_best_kicker():
    assert best("AS AD KH KC QS QD 2H") == (TWO_PAIR, (12, 11, 10))

def test_three_pairs_with_a_low_third_pair():
    assert best("AS AD KH KC 3S 3D 2H") == (TWO_PAIR, (12, 11, 1))

def test_flush_and_straight_that_share_cards_is_a_flush():
    assert best("5H 6H 7H 9H KH 8C 10D") == (FLUSH, (11, 7, 5, 4, 3))

def test_straight_flush_hidden_among_seven():
    assert best("5H 6H 7H 8H 9H AC AD") == (STRAIGHT_FLUSH, (7,))

def test_six_card_flush_uses_the_top_five():
    assert best("2H 4H 7H 9H JH KH") == (FLUSH, (11, 9, 7, 5, 2))

def test_seven_card_flush_uses_the_top_five():
    assert best("2H 4H 7H 9H JH KH AH") == (FLUSH, (12, 11, 9, 7, 5))

def test_hidden_wheel():
    assert best("AS 2D 3H 4C 5S KD 9H") == (STRAIGHT, (3,))

def test_a_six_high_straight_beats_the_wheel_in_the_same_hand():
    assert best("AS 2D 3H 4C 5S 6D KH") == (STRAIGHT, (4,))

def test_ace_high_straight_is_not_the_wheel():
    assert best("10S JD QH KC AS 2D 3H") == (STRAIGHT, (12,))

def test_quads_beat_the_full_house_also_present():
    assert best("9S 9D 9H 9C 2S 2D 2H") == (FOUR_OF_A_KIND, (7, 0))

def test_two_sets_of_trips_make_a_full_house():
    assert best("KS KD KH 9C 9D 9S 2H") == (FULL_HOUSE, (11, 7))

def test_the_better_pair_is_used_in_a_full_house():
    assert best("KS KD KH 9C 9D 4S 4H") == (FULL_HOUSE, (11, 7))

def test_hole_card_decides():
    board = "KS 7D 4H 2C 9S"
    trips = best(f"4S 4D {board}")
    pair = best(f"KD 3C {board}")
    assert trips[0] == THREE_OF_A_KIND and pair[0] == ONE_PAIR
    assert trips > pair

@pytest.mark.parametrize("text", [
    "AS AD KH KC QS QD 2H", "5H 6H 7H 9H KH 8C 10D", "9S 9D 9H 9C 2S 2D 2H",
    "AS 2D 3H 4C 5S KD 9H", "2C 3D AS KD QH JC 9S",
])
def test_card_order_never_changes_best_hand(text):
    cards = hand(text)
    expected = best_hand(cards)
    rng = random.Random(3)
    for _ in range(20):
        rng.shuffle(cards)
        assert best_hand(cards) == expected


# ------------------------------------------------ best_hand: properties over random hands
def test_more_cards_never_lower_the_score():
    rng = random.Random(5)
    cards = Deck().cards
    for _ in range(200):
        seven = rng.sample(cards, 7)
        assert best_hand(seven[:5]) <= best_hand(seven[:6]) <= best_hand(seven)

def test_best_hand_is_the_best_of_its_five_card_hands():
    rng = random.Random(6)
    cards = Deck().cards
    for _ in range(50):
        six = rng.sample(cards, 6)
        assert best_hand(six) == max(evaluate_5(list(c)) for c in combinations(six, 5))


# ------------------------------------------------ frequencies (the strongest correctness check)
EXPECTED_7 = {HIGH_CARD: 0.1741, ONE_PAIR: 0.4380, TWO_PAIR: 0.2350,
              THREE_OF_A_KIND: 0.0483, STRAIGHT: 0.0462, FLUSH: 0.0303,
              FULL_HOUSE: 0.0260, FOUR_OF_A_KIND: 0.00168, STRAIGHT_FLUSH: 0.00031}

def test_seven_card_category_frequencies():
    random.seed(12345)
    n = 20_000
    counts = Counter()
    for _ in range(n):
        deck = Deck()
        deck.shuffle()
        seven = [deck.deal_card() for _ in range(7)]
        counts[best_hand(seven)[0]] += 1
    for category, p in EXPECTED_7.items():
        observed = counts[category] / n
        tolerance = 4 * sqrt(p * (1 - p) / n)
        assert abs(observed - p) <= tolerance, (
            f"category {category}: observed {observed:.4f}, "
            f"expected {p:.4f} +/- {tolerance:.4f}")

EXPECTED_5 = {HIGH_CARD: 0.5012, ONE_PAIR: 0.4226, TWO_PAIR: 0.0475, THREE_OF_A_KIND: 0.0211}

def test_five_card_frequencies_of_the_common_categories():
    rng = random.Random(2024)
    cards = Deck().cards
    n = 20_000
    counts = Counter(evaluate_5(rng.sample(cards, 5))[0] for _ in range(n))
    for category, p in EXPECTED_5.items():
        observed = counts[category] / n
        tolerance = 4 * sqrt(p * (1 - p) / n)
        assert abs(observed - p) <= tolerance, (
            f"category {category}: observed {observed:.4f}, expected {p:.4f}")
    assert counts[STRAIGHT] + counts[FLUSH] + counts[FULL_HOUSE] > 0     # rare ones do occur


# ------------------------------------------------ describe_hand
@pytest.mark.parametrize("text, expected", [
    ("AS JD 8H 5C 2S", "Ace-high"),
    ("KS 9D 7H 5C 2S", "King-high"),
    ("AS AD 5H 4C 2S", "Pair of Aces"),
    ("6S 6D AH 4C 2S", "Pair of Sixes"),
    ("QS QD 4H 4C AS", "Two Pair, Queens and Fours"),
    ("QS QD QH 5C 2S", "Three of a Kind, Queens"),
    ("5S 6D 7H 8C 9S", "Nine-high straight"),
    ("AS 2D 3H 4C 5S", "Five-high straight"),
    ("10S JD QH KC AS", "Ace-high straight"),
    ("AH 9H 7H 5H 3H", "Ace-high flush"),
    ("7S 5S 4S 3S 2S", "Seven-high flush"),
    ("KS KD 9H 9C 9S", "Nines full of Kings"),
    ("KS KD KH 9C 9S", "Kings full of Nines"),
    ("9S 9D 9H 9C 2S", "Four of a Kind, Nines"),
    ("5H 6H 7H 8H 9H", "Nine-high straight flush"),
    ("AS 2S 3S 4S 5S", "Five-high straight flush"),
    ("10S JS QS KS AS", "Royal Flush"),
])
def test_describe_hand(text, expected):
    assert describe_hand(score(text)) == expected

@pytest.mark.parametrize("index", range(13))
def test_every_rank_has_the_right_pair_name(index):
    rank = RANKS[index]
    k = [r for r in RANKS if r != rank][:3]
    text = f"{rank}S {rank}D {k[0]}H {k[1]}C {k[2]}H"
    assert describe_hand(score(text)) == f"Pair of {PLURALS[index]}"

@pytest.mark.parametrize("index", range(13))
def test_every_rank_has_the_right_trips_and_quads_name(index):
    rank = RANKS[index]
    x, y = [r for r in RANKS if r != rank][:2]
    assert describe_hand(score(f"{rank}S {rank}D {rank}H {x}C {y}S")) == f"Three of a Kind, {PLURALS[index]}"
    assert describe_hand(score(f"{rank}S {rank}D {rank}H {rank}C {x}S")) == f"Four of a Kind, {PLURALS[index]}"

@pytest.mark.parametrize("high", range(3, 13))
def test_every_straight_has_the_right_name(high):
    if high == 3:
        text = "AS 2D 3H 4C 5S"                                 # the wheel
    else:
        r = RANKS[high - 4: high + 1]
        text = f"{r[0]}S {r[1]}D {r[2]}H {r[3]}C {r[4]}S"
    assert describe_hand(score(text)) == f"{NAMES[high]}-high straight"

def test_describe_hand_never_returns_none_or_empty():
    rng = random.Random(8)
    cards = Deck().cards
    for _ in range(300):
        text = describe_hand(best_hand(rng.sample(cards, 7)))
        assert isinstance(text, str) and text.strip()

def test_describe_hand_unknown_category_raises():
    with pytest.raises(ValueError):
        describe_hand((99, (0,)))