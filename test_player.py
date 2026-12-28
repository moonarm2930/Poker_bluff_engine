import pytest
from card import Card
from deck import Deck
from player import Player
from action import Action,ActionType
deck= Deck()
def test_player():
    player=Player("Manorom",1000)
    assert player.hand == []
    player.hand=['1A','2B']
    assert player.hand == ['1A','2B']
    player.clear_hand()
    assert player.hand == []
    deck.deal_card()
    assert player.hand == []
def test_receive_card():
    player=Player("Mano",1000)
    player.hand = ['1A','2A']
    player.receive_card('3A')
    assert player.hand == ['1A','2A','3A']
def test_get_action():
    p = Player("Manorom",1000)
    dummy_snap = {}
    with pytest.raises(NotImplementedError):
        p.get_action(dummy_snap)