import random
import pytest
from player import Player,PlayerStates
from engine import PokerEngine
from action import Action,ActionType
from helper import hand
from bots import CallBot
from evaluator import best_hand
from game import play_betting_round,play_hand,betting_possible,play_session,resolve_hand,showdown
def make_engine(n=6,chips =100000):
    players = [CallBot(name=f"Player_{i}", chips = chips) for i in range(n)]
    engine = PokerEngine(players,20,30)
    return engine,players
class ChaosBot(Player):
    def get_action(self,snapshot):
        possible_actions = snapshot["legal_actions"]["action_list"]
        legal = snapshot["legal_actions"]
        chosen = random.choice(possible_actions)
        if chosen == ActionType.RAISE:
            return Action(ActionType.RAISE,random.randint(legal["min_raise"],legal["max_raise"]))
        if chosen == ActionType.BET:
            return Action(ActionType.BET,random.randint(snapshot["big_blind"],self.chips))
        else:
            return Action(chosen)
class FoldBot(Player):
    def get_action(self,snapshot):
        return Action(ActionType.FOLD)
def make_fold_engine(n=6,chips =100000):
    players = [FoldBot(name=f"Player_{i}", chips = chips) for i in range(n)]
    engine = PokerEngine(players,20,30)
    return engine,players
def make_chaos_engine(n=6,chips =100000):
    players = [ChaosBot(name=f"Player_{i}", chips = chips) for i in range(n)]
    engine = PokerEngine(players,20,30)
    return engine,players

def total_chips(engine):
    return sum(player.chips for player in engine.players) + engine.pot

def test_play_betting_round():
    engine, players = make_engine()
    engine.start_hand()
    play_betting_round(engine)
    assert engine.players_to_act == []
    assert total_chips(engine) == 6 * 100000

def test_early_stop():
    engine, players = make_fold_engine()
    engine.start_hand()
    play_betting_round(engine)
    assert engine.is_hand_over_early()
    assert len(engine.players_in_hand()) == 1

def test_betting_possible():
    engine, players = make_engine()
    engine.players_to_act = []
    assert betting_possible(engine) is False
    engine.players_to_act = [players[0]]
    assert betting_possible(engine) is False
    engine.players_to_act = [players[0], players[1]]
    assert betting_possible(engine) is True
def test_showdown():
    engine , players = make_engine()
    engine.start_hand()
    engine.deal_community(3)
    engine.deal_community(1)
    engine.deal_community(1)
    assert len(showdown(engine)) >= 1
def test_early_resolve_hand():
    engine, players = make_fold_engine()
    engine.start_hand()
    play_betting_round(engine)
    pot_before = engine.pot
    survivor = engine.players_in_hand()[0]
    result = resolve_hand(engine)
    assert result["showdown"] is False
    assert result["winners"] == [survivor]
    assert result["payouts"][survivor.name] == pot_before
    assert engine.pot == 0
def test_play_hand():
    engine , player = make_engine()
    result = play_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in engine.players) == 600000
    assert engine.dealer_position == 1
    assert len(engine.community_cards) == 5
    assert result["showdown"] is True
    assert len(result["winners"]) >= 1
def test_fold_out_hand():
    engine ,players = make_fold_engine()
    result = play_hand(engine)
    assert len(engine.community_cards) == 0
    assert result["showdown"] is False
    assert engine.pot == 0
    assert sum(p.chips for p in engine.players) == 600000
    assert engine.dealer_position == 1
def test_logged_streets():
    engine ,players = make_engine()
    result = play_hand(engine)
    logged_streets = {entry["street"] for entry in engine.action_history}
    assert {"preflop", "flop", "turn", "river"}.issubset(logged_streets)

def test_result_shape_and_payout_conservation():
    engine,players=make_engine()
    chips_before = {p.name: p.chips for p in players}
    result = play_hand(engine)
    assert {"winners", "payouts", "showdown"}.issubset(result.keys())
    total_payouts = sum(result["payouts"].values()) if isinstance(result["payouts"], dict) else sum(result["payouts"])
    assert total_payouts > 0
    total_contributed = sum(
        chips_before[p.name] - (p.chips - result["payouts"].get(p.name, 0))
        for p in players
    )
    assert total_payouts == total_contributed
def test_play_session():
    engine,players = make_engine()
    play_session(engine,5)
    assert engine.pot + sum(p.chips for p in players) == 600000
def test_player_zero():
    players = [CallBot(name=f"Player_{i}", chips =100000 ) for i in range(5)]
    players.append(CallBot(name=f"Player_{6}", chips =0 ))
    engine = PokerEngine(players,20,30)
    play_session(engine, 1)
    assert players[5].hand==[]
    assert players[5].chips==0
    assert sum(p.chips for p in players) == 500000
        
def test_dealer_position():
    engine,players=make_engine()
    play_session(engine,6)
    assert engine.dealer_position == 0

def test_events_order_and_content():
    engine, players = make_engine()
    events = []
    play_hand(engine, on_event=lambda kind, data: events.append((kind, data)))
    kinds = [k for k, _ in events]
    assert kinds[0] == "hand_start"
    assert kinds[-1] == "hand_over"
    assert [d["street"] for k, d in events if k == "street"] == ["flop", "turn", "river"]
    assert kinds.count("action") == len(engine.action_history)
    for _, data in events:
        assert not any(isinstance(v, Player) for v in data.values())
def test_showdown_winners_are_really_best():
    random.seed(99)
    engine, players = make_engine() 
    for _ in range(200):
        result = play_hand(engine)
        if not result["showdown"]:
            continue
        in_hand = engine.players_in_hand()
        scores = {p: best_hand(p.hand + engine.community_cards) for p in in_hand}
        top = max(scores.values())
        expected = {p for p in in_hand if scores[p] == top}
        assert set(result["winners"]) == expected
def test_clear_winner():
    engine,players = make_engine(n=3)
    engine.start_hand()
    engine.community_cards= hand("KS 7D 4H 2C 9S")
    players[0].hand= hand("KD 3C")
    players[1].hand= hand("AH QD")
    players[2].hand= hand("8S 6D")
    result = play_hand(engine)
    assert showdown(engine) == [players[0]]
def test_board_tie():
    engine,players = make_engine(n=3)
    engine.start_hand()
    engine.community_cards= hand("5S 6D 7H 8C 9S")
    players[0].hand= hand("2D 2H")
    players[1].hand= hand("3C 3D")
    players[2].hand= hand("KS KD")
    assert set(showdown(engine)) == {players[0],players[1],players[2]}
def test_fold_no_win():
    engine,players = make_engine(n=3)
    engine.start_hand()
    engine.community_cards= hand("2S 6D 7H 2C 9S")
    players[0].hand= hand("2D 2H")
    players[1].hand= hand("3C 3D")
    players[2].hand= hand("KS KD")
    players[0].state = PlayerStates.OUT
    assert players[0] not in showdown(engine)
def test_all_in_win():
    engine,players = make_engine(n=3)
    engine.start_hand()
    engine.community_cards= hand("2S 6D 7H 2C 9S")
    players[0].hand= hand("2D 2H")
    players[1].hand= hand("3C 3D")
    players[2].hand= hand("KS KD")
    players[0].state = PlayerStates.ALL_IN
    assert showdown(engine) == [players[0]]