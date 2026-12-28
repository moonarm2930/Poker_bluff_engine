import pytest
from deck import Deck

def test_deck():
    deck1= Deck()
    assert Deck.cards_remaining(deck1) == 52
    Deck.deal_card(deck1)
    assert Deck.cards_remaining(deck1) == 51
    for i in range(50):
        Deck.deal_card(deck1)
    assert Deck.cards_remaining(deck1) == 1
def test_empty_deck():
    deck= Deck()
    for i in range(52):
        Deck.deal_card(deck)
    with pytest.raises(ValueError):
        Deck.deal_card(deck)
def test_shuffle():
    deck= Deck()
    deck.shuffle()
    assert Deck.cards_remaining(deck) == 52