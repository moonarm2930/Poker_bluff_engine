import copy
import dataclasses
import pathlib
import random
import bots
from engine import PokerEngine
from game import play_hand
from helper import hand
from personality import PERSONALITIES
from player import Player, PlayerStates
import pytest
from action import ActionType,Action
from bots import CallBot,StrategyBot
def cheap(name="Nitpick"):
    """A copy of a preset that runs only 10 simulations, so tests stay fast."""
    return dataclasses.replace(PERSONALITIES[name], simulations=10)

def make_table(seed=1, name="Nitpick"):
    """3 players, blinds 10/20. The bot is seat 0, so it is the first to act."""
    bot = StrategyBot("Hero", 1000, cheap(name), random.Random(seed))
    players = [bot, Player("P1", 1000), Player("P2", 1000)]
    engine = PokerEngine(players, 10, 20)
    engine.start_hand()
    return engine, bot

BET_OPTIONS = (ActionType.CHECK, ActionType.ALL_IN, ActionType.BET)
FACING = (ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN)

def fake_snapshot(cards="AS AD", board="", to_call=20, allowed=FACING):
    """A snapshot made by hand: no engine involved."""
    return {
        "seat": 0, "dealer_position": 0, "to_call": to_call, "pot_size": 30,
        "hand": hand(cards), "community_cards": hand(board),
        "players_data": {n: {"position": i, "state": PlayerStates.ACTIVE} for i, n in enumerate("ABC")},
        "legal_actions": {"action_list": list(allowed), "to_call": to_call,"min_raise": 20, "max_raise": 980, "min_bet": 20, "max_bet": 1000},        "hand_number": 1, "previous_history": [], "action_history": [], "street": "flop"    }
def test_get_action():
    bot1 = CallBot("player1",1000)
    bot2 = CallBot("player2",1000)
    bot3 = CallBot("player3",1000)
    players =[bot1,bot2,bot3]
    engine = PokerEngine(players ,20 ,30)
    engine.start_hand()
    snapshot = engine.build_snapshot(engine.players_to_act[0])
    action = bot1.get_action(snapshot)
    assert action.action_type is ActionType.CALL
def test_facing_a_bet():
    bot1 = CallBot("player1",1000)
    bot2 = CallBot("player2",1000)
    bot3 = CallBot("player3",1000)
    players =[bot1,bot2,bot3]
    engine = PokerEngine(players ,20 ,30)
    engine.start_betting_round()
    snapshot = engine.build_snapshot(engine.players_to_act[0])
    action = bot2.get_action(snapshot)
    assert action.action_type is ActionType.CHECK
def test_apply_action_succeeds():
    bot1 = CallBot("player1",1000)
    bot2 = CallBot("player2",1000)
    bot3 = CallBot("player3",1000)
    players =[bot1,bot2,bot3]
    engine = PokerEngine(players ,20 ,30)
    engine.start_hand()
    snapshot = engine.build_snapshot(engine.players_to_act[0])
    action = bot1.get_action(snapshot)
    engine.apply_action(bot1,action)
    assert engine.pot + bot1.chips + bot2.chips + bot3.chips == 3000
def test_BB_actions():
    bot1 = CallBot("player1",1000)
    bot2 = CallBot("player2",1000)
    bot3 = CallBot("player3",1000)
    players =[bot1,bot2,bot3]
    engine = PokerEngine(players ,20 ,30)
    engine.start_hand()
    engine.apply_action(bot1, Action(ActionType.CALL))
    engine.apply_action(bot2, Action(ActionType.CALL))
    snapshot=engine.build_snapshot(engine.players_to_act[0])
    assert snapshot["to_call"] == 0
    assert ActionType.CHECK in snapshot["legal_actions"]["action_list"]
    assert engine.players_to_act == [bot3]
def test_without_engine():
    bot = CallBot("x", 1000)
    snapshot = {"legal_actions": {"action_list": [ActionType.CHECK]}}
    assert bot.get_action(snapshot).action_type is ActionType.CHECK

def test_fallback_to_fold():
    bot = CallBot("x", 1000)
    snapshot = {"legal_actions": {"action_list": [ActionType.FOLD]}}
    assert bot.get_action(snapshot).action_type is ActionType.FOLD

def test_empty_list_raises():
    bot = CallBot("x", 1000)
    snapshot = {"legal_actions": {"action_list": []}}
    with pytest.raises(ValueError):
        bot.get_action(snapshot)
def test_inheritance():
    bot = CallBot("Hero", chips=1500)
    
    assert isinstance(bot, Player)
    assert bot.name == "Hero"
    assert bot.chips == 1500
def test_strategy_bot_construction():
    pers = cheap()
    bot = StrategyBot("Nitpick", 1000, pers)
    assert isinstance(bot, Player)
    assert bot.name == "Nitpick" and bot.chips == 1000
    assert bot.personality is pers
    assert isinstance(bot.rng, random.Random)

def test_returns_a_legal_action():
    engine, bot = make_table()
    snapshot = engine.build_snapshot(bot)
    action = bot.get_action(snapshot)
    assert isinstance(action, Action)
    assert action.action_type in snapshot["legal_actions"]["action_list"]

def test_engine_accepts_the_action():
    engine, bot = make_table()
    action = bot.get_action(engine.build_snapshot(bot))
    engine.apply_action(bot, action)                   # must not raise
    assert bot not in engine.players_to_act
    assert engine.pot + sum(p.chips for p in engine.players) == 3000

def test_same_seed_same_action():
    engine, bot = make_table(seed=7)
    snapshot = engine.build_snapshot(bot)              # ONE snapshot for both bots
    twin = StrategyBot("Twin", 1000, cheap(), random.Random(7))
    a = bot.get_action(snapshot)
    b = twin.get_action(snapshot)
    assert (a.action_type, a.amount) == (b.action_type, b.amount)

def test_works_from_a_hand_built_snapshot():
    bot = StrategyBot("Hero", 1000, cheap(), random.Random(1))
    snapshot = fake_snapshot()
    action = bot.get_action(snapshot)
    assert action.action_type in snapshot["legal_actions"]["action_list"]

@pytest.mark.parametrize("board", ["", "2C 7H 9D", "2C 7H 9D JS", "2C 7H 9D JS KH"])
def test_legal_on_every_street(board):
    bot = StrategyBot("Hero", 1000, cheap(), random.Random(1))
    snapshot = fake_snapshot(board=board)
    assert bot.get_action(snapshot).action_type in snapshot["legal_actions"]["action_list"]

def test_strong_hand_raises_when_facing_a_bet():
    pers = dataclasses.replace(cheap(), simulations=200, aggression=1.0)
    bot = StrategyBot("Hero", 1000, pers, random.Random(1))
    action = bot.get_action(fake_snapshot("AS AD"))
    assert action.action_type == ActionType.RAISE
    assert 20 <= action.amount <= 980

def test_strong_hand_bets_when_nothing_to_call():
    pers = dataclasses.replace(cheap(), simulations=200, aggression=1.0)
    bot = StrategyBot("Hero", 1000, pers, random.Random(1))
    action = bot.get_action(fake_snapshot("AS AD", to_call=0, allowed=BET_OPTIONS))
    assert action.action_type == ActionType.BET
    assert 20 <= action.amount <= 1000

def test_weak_hand_folds_when_facing_a_bet():
    pers = dataclasses.replace(cheap(), simulations=200)
    bot = StrategyBot("Hero", 1000, pers, random.Random(1))
    assert bot.get_action(fake_snapshot("7D 2C")).action_type == ActionType.FOLD

def test_bot_does_not_modify_the_snapshot():
    bot = StrategyBot("Hero", 1000, cheap(), random.Random(1))
    snapshot = fake_snapshot()
    before = copy.deepcopy(snapshot)
    bot.get_action(snapshot)
    assert snapshot == before

def test_personality_is_never_changed():
    pers = cheap()
    bot = StrategyBot("Hero", 1000, pers, random.Random(3))
    for _ in range(20):
        bot.get_action(fake_snapshot())
    assert bot.personality is pers
    assert pers == cheap()

def test_bots_module_does_not_import_the_engine():
    source = pathlib.Path(bots.__file__).read_text(encoding="utf-8")
    assert "import engine" not in source
    assert "from engine" not in source

def test_three_strategy_bots_play_a_full_hand():
    names = ["Nitpick", "Shark", "Wildcard"]
    players = [StrategyBot(n, 1000, cheap(n), random.Random(i)) for i, n in enumerate(names)]
    engine = PokerEngine(players, 10, 20)
    play_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in players) == 3000