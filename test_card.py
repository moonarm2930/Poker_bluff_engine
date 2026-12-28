import pytest
from card import Card
def test_repr():
    card1=Card('3', "spade")
    assert repr(card1) == "Card(rank ='3', suit ='spade')"
def test_invalid_rank():
    with pytest.raises(ValueError):
        card2=Card('12',"Spade")
def test_string():
    card3=Card('9',"Club")
    assert str(card3) == "9♣"
def  test_normalize():
    card1=Card('a', "spade")
    assert str(card1) == "A♠"
RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
SUITS = ['spade', 'heart', 'diamond', 'club']


# ------------------------------------------------ value (used by the evaluator)
@pytest.mark.parametrize("rank, value", [
    ('2', 0), ('3', 1), ('9', 7), ('10', 8), ('J', 9), ('Q', 10), ('K', 11), ('A', 12),
])
def test_value(rank, value):
    assert Card(rank, 'spade').value == value

def test_value_is_the_position_in_ranks():
    for index, rank in enumerate(Card.RANKS):
        assert Card(rank, 'heart').value == index

def test_value_does_not_depend_on_the_suit():
    assert len({Card('K', s).value for s in SUITS}) == 1

def test_ace_is_highest_and_two_is_lowest():
    cards = [Card(r, 'club') for r in RANKS]
    assert max(cards, key=lambda c: c.value).rank == 'A'
    assert min(cards, key=lambda c: c.value).rank == '2'

def test_sorting_by_value():
    cards = [Card('K', 'spade'), Card('2', 'heart'), Card('A', 'club'), Card('10', 'diamond')]
    assert [c.rank for c in sorted(cards, key=lambda c: c.value)] == ['2', '10', 'K', 'A']


# ------------------------------------------------ text forms
def test_repr():
    assert repr(Card('3', 'spade')) == "Card(rank ='3', suit ='spade')"

@pytest.mark.parametrize("suit, symbol", [
    ('spade', '♠'), ('heart', '♥'), ('diamond', '♦'), ('club', '♣'),
])
def test_str_uses_the_suit_symbol(suit, symbol):
    assert str(Card('A', suit)) == f"A{symbol}"

def test_str_of_ten():
    assert str(Card('10', 'club')) == "10♣"

def test_str_in_a_list_uses_str_not_repr():
    assert " ".join(str(c) for c in [Card('A', 'spade'), Card('K', 'heart')]) == "A♠ K♥"


# ------------------------------------------------ input is cleaned up
def test_lower_case_rank_is_accepted():
    assert str(Card('a', 'spade')) == "A♠"

def test_suit_is_case_insensitive():
    assert Card('A', 'SPADE').suit == 'spade'
    assert Card('A', 'Spade').suit == 'spade'

def test_spaces_are_stripped():
    card = Card('  k ', '  CLUB ')
    assert card.rank == 'K'
    assert card.suit == 'club'

@pytest.mark.parametrize("rank, expected", [(10, '10'), (2, '2'), (9, '9')])
def test_integer_ranks_are_accepted(rank, expected):
    assert Card(rank, 'heart').rank == expected


# ------------------------------------------------ invalid input
@pytest.mark.parametrize("rank", ['12', '1', '0', '', 'X', 'ace', '11', '100', 'B', None])
def test_invalid_rank_raises(rank):
    with pytest.raises(ValueError):
        Card(rank, 'spade')

@pytest.mark.parametrize("suit", ['spades', 'hearts', '', 'x', 'S', 'H', 'clubs', None])
def test_invalid_suit_raises(suit):
    with pytest.raises(ValueError):
        Card('A', suit)


# ------------------------------------------------ equality
def test_equal_cards():
    assert Card('A', 'spade') == Card('A', 'spade')

def test_equality_ignores_how_it_was_typed():
    assert Card('a', 'SPADE') == Card(' A ', 'spade')

def test_different_suit_is_not_equal():
    assert Card('A', 'spade') != Card('A', 'heart')

def test_different_rank_is_not_equal():
    assert Card('A', 'spade') != Card('K', 'spade')

@pytest.mark.parametrize("other", ["A♠", 12, None, ('A', 'spade'), [Card('A', 'spade')]])
def test_not_equal_to_other_types(other):
    assert Card('A', 'spade') != other

def test_card_in_a_list_uses_equality():
    cards = [Card('K', 'heart'), Card('A', 'spade')]
    assert Card('A', 'spade') in cards
    assert Card('A', 'club') not in cards
    assert cards.index(Card('A', 'spade')) == 1


# ------------------------------------------------ hashing
def test_equal_cards_have_equal_hashes():
    assert hash(Card('A', 'spade')) == hash(Card('a', 'SPADE'))

def test_set_removes_duplicates():
    assert len({Card('A', 'spade'), Card('A', 'spade'), Card('K', 'spade')}) == 2

def test_card_as_a_dictionary_key():
    table = {Card('A', 'spade'): "ace"}
    assert table[Card('a', 'spade')] == "ace"

def test_set_operations_work_for_removing_known_cards():
    deck = {Card(r, s) for r in RANKS for s in SUITS}
    known = {Card('A', 'spade'), Card('A', 'heart')}
    assert len(deck - known) == 50


# ------------------------------------------------ the whole deck
def test_every_rank_and_suit_combination_is_a_different_card():
    assert len({Card(r, s) for r in RANKS for s in SUITS}) == 52

def test_class_constants_are_consistent():
    assert Card.RANKS == RANKS
    assert Card.input_suits == SUITS
    assert len(Card.SUITS) == 4
    assert [Card.suit_map[s] for s in SUITS] == Card.SUITS