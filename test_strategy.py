from player import Player,PlayerStates
import pytest
from action import ActionType,Action
from personality import Personality
from strategy import (required_equity,position_value,count_opponents,needed_equity,value_threshold,wanted_action,clamp,choose_action,FALLBACKS)
from engine import PokerEngine
import random
import dataclasses
import pytest
from strategy import (count_opponents, needed_equity, value_threshold,wanted_action, choose_action)
ACTIVE, OUT, ALL_IN = PlayerStates.ACTIVE, PlayerStates.OUT, PlayerStates.ALL_IN
FACING = (ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN)
snap = {
    "seat": 1, "dealer_position": 0, "to_call": 30, "pot_size": 50,
    "players_data": {
        "A": {"position": 0, "state": PlayerStates.ACTIVE},
        "B": {"position": 1, "state": PlayerStates.ACTIVE},
        "C": {"position": 2, "state": PlayerStates.ACTIVE},
    },
}
def make_snap(to_call=30, pot=50, allowed=FACING, seat=1, states=(ACTIVE, ACTIVE, ACTIVE)):
    """A 3-player table: A, B, C at seats 0, 1, 2. Dealer is seat 0. We are `seat`."""
    return {"seat": seat, "dealer_position": 0, "to_call": to_call, "pot_size": pot,"players_data": {name: {"position": i, "state": s}for i, (name, s) in enumerate(zip("ABC", states))},"legal_actions": {"action_list": list(allowed), "to_call": to_call,"min_raise": 30, "max_raise": 970, "min_bet": 30, "max_bet": 1000},}
P = Personality("T", tightness=0.05, aggression=0.5, bet_size=0.7, multiway_caution=0.02)
def test_count_opponents():
    assert count_opponents(make_snap())==2                              
    assert count_opponents(make_snap(states=(ACTIVE, ACTIVE, OUT))) == 1  # C folded
    assert count_opponents(make_snap(states=(ACTIVE, ACTIVE, ALL_IN))) == 2  # all-in still counts
def test_needed_equity_value():
    assert needed_equity(make_snap(), P) == pytest.approx(0.3708, abs=1e-4)

def test_needed_equity_nothing_to_call():
    assert needed_equity(make_snap(to_call=0), P) == pytest.approx(0.055)

def test_dealer_needs_less_than_first_to_act():
    first = needed_equity(make_snap(seat=1), P)
    dealer = needed_equity(make_snap(seat=0), P)
    assert first - dealer == pytest.approx(0.03)      # the position bonus
def test_value_threshold():
    assert value_threshold(make_snap(), P) == pytest.approx(0.5033, abs=1e-4)
def test_fold_when_equity_too_low():
    assert wanted_action(make_snap(), 0.05, P, random.Random(0)) == ActionType.FOLD

def test_call_in_the_middle_zone():
    assert wanted_action(make_snap(), 0.40, P, random.Random(0)) == ActionType.CALL

def test_strong_hand_aggression_decides():
    always = dataclasses.replace(P, aggression=1.0)   # the roll always succeeds
    never = dataclasses.replace(P, aggression=0.0)    # the roll always fails
    assert wanted_action(make_snap(), 0.90, always, random.Random(0)) == ActionType.RAISE
    assert wanted_action(make_snap(), 0.90, never, random.Random(0)) == ActionType.CALL
def test_never_folds_when_it_can_check():
    snap = make_snap(to_call=0, allowed=(ActionType.CHECK, ActionType.ALL_IN, ActionType.BET))
    for i in range(21):
        for aggression in (0.0, 1.0):
            pers = dataclasses.replace(P, aggression=aggression)
            assert wanted_action(snap, i / 20, pers, random.Random(0)) != ActionType.FOLD

def test_strong_hand_bets_when_nothing_to_call():
    snap = make_snap(to_call=0, allowed=(ActionType.CHECK, ActionType.ALL_IN, ActionType.BET))
    always = dataclasses.replace(P, aggression=1.0)
    assert wanted_action(snap, 0.90, always, random.Random(0)) == ActionType.BET
    assert wanted_action(snap, 0.00, always, random.Random(0)) == ActionType.CHECK
@pytest.mark.parametrize("pot, expected", [(50, 35), (10, 30), (5000, 970)])
def test_raise_size_stays_within_limits(pot, expected):
    always = dataclasses.replace(P, aggression=1.0)
    action = choose_action(make_snap(pot=pot), 0.90, always, random.Random(0))
    assert action.action_type == ActionType.RAISE
    assert action.amount == expected

def test_falls_back_to_call_when_raise_is_not_legal():
    snap = make_snap(allowed=(ActionType.FOLD, ActionType.CALL, ActionType.ALL_IN))
    always = dataclasses.replace(P, aggression=1.0)
    action = choose_action(snap, 0.90, always, random.Random(0))
    assert action.action_type == ActionType.CALL
    assert action.amount is None

def test_no_legal_action_raises():
    with pytest.raises(ValueError):
        choose_action(make_snap(allowed=()), 0.90, P, random.Random(0))

def test_same_seed_same_action():
    a = choose_action(make_snap(), 0.90, P, random.Random(7))
    b = choose_action(make_snap(), 0.90, P, random.Random(7))
    assert (a.action_type, a.amount) == (b.action_type, b.amount)
def test_require_entity():
    assert required_equity(50,150) == 0.25
    assert required_equity(0,100) == 0
    assert required_equity(0,0) == 0
    assert required_equity(30,0) == 1
    with pytest.raises(ValueError):
        required_equity(50,-100)
def test_clamp():
    assert clamp(5, 10, 20) == 10
    assert clamp(25, 10, 20) == 20
    assert clamp(15, 10, 20) == 15
            
PRESETS = ["tight", "loose", "aggressive", "passive", "balanced"]
def build_just_start_hand(seed: int):
    """Situation 1: Fresh hand just started; action is on the first player to act."""
    engine = PokerEngine(seed=seed)
    engine.start_hand()
    player = engine.players_to_act
    return engine, player


def build_bb_option(seed: int):
    """Situation 2: First two players call, leaving the big blind with an option."""
    engine = PokerEngine(seed=seed)
    engine.start_hand()

    # First two players call
    for _ in range(2):
        p = engine.current_player
        engine.apply_action(p, Action(ActionType.CALL))

    player = engine.current_player
    return engine, player


def build_fresh_empty_players_to_act(seed: int):
    """Situation 3: Empty players_to_act queue cleared before starting a betting round."""
    engine = PokerEngine(seed=seed)
    engine.start_hand()
    engine.players_to_act.clear()
    engine.start_betting_round()

    player = engine.current_player
    return engine, player


def build_short_stack_blinds(seed: int):
    """Situation 4: Player 0 has a short stack (35 chips) against 20/30 blinds."""
    engine = PokerEngine(seed=seed, small_blind=20, big_blind=30)
    engine.players[0].chips = 35
    engine.start_hand()

    player = engine.current_player
    return engine, player

SITUATIONS = [
    ("just_start_hand", build_just_start_hand),
    ("bb_option", build_bb_option),
    ("fresh_empty_players_to_act", build_fresh_empty_players_to_act),
    ("short", build_short_stack_blinds),
]


def run_engine_verification():
    """Loops through all situations, presets, equities, and seeds."""
    equities = [i / 20.0 for i in range(21)]  # 0.00 to 1.00 in 0.05 increments
    seeds = range(3)  # 0, 1, 2

    for situation_name, builder in SITUATIONS:
        for preset_name in PRESETS:
            preset = PRESETS[preset_name]
            for equity in equities:
                for seed in seeds:
                    engine, player = builder(seed)
                    snapshot = engine.get_snapshot(player)
                    action = choose_action(
                        snapshot=snapshot,
                        equity=equity,personality=preset,
                        seed=seed,
                    )
                    legal_types = snapshot.legal_actions.action_list
                    assert action.action_type in legal_types, (
                        f"Illegal action '{action.action_type}' in situation '{situation_name}' "
                        f"(preset={preset_name}, equity={equity}, seed={seed}). "
                        f"Expected one of: {legal_types}"
                    )
                    try:
                        engine.apply_action(player, action)
                    except Exception as exc:
                        pytest.fail(
                            f"apply_action raised {type(exc).__name__}: {exc} | "
                            f"situation={situation_name}, preset={preset_name}, "
                            f"equity={equity}, seed={seed}, action={action}"
                        )
# ---------- position_value with hand-built snapshots
def test_first_to_act_after_flop_is_zero():
    assert position_value(make_snap(seat=1)) == 0.0          # seat left of the dealer

def test_dealer_is_last_and_best():
    assert position_value(make_snap(seat=0)) == 1.0

def test_middle_seat():
    assert position_value(make_snap(seat=2)) == pytest.approx(0.5)

def test_all_in_player_is_skipped():
    states = (ACTIVE, ACTIVE, ALL_IN)                         # C can't act any more
    assert position_value(make_snap(seat=1, states=states)) == 0.0
    assert position_value(make_snap(seat=0, states=states)) == 1.0

def test_only_active_player_is_one():
    states = (OUT, ACTIVE, OUT)
    assert position_value(make_snap(seat=1, states=states)) == 1.0

def test_inactive_player_raises():
    with pytest.raises(ValueError):
        position_value(make_snap(seat=2, states=(ACTIVE, ACTIVE, OUT)))


# ---------- position_value with a real engine
def make_table(n=6):
    players = [Player(f"P{i}", 1000) for i in range(n)]
    engine = PokerEngine(players, 10, 20)
    engine.start_hand()
    return engine, players

def values(engine, players):
    return [position_value(engine.build_snapshot(p)) for p in players]

def test_real_table_positions():
    engine, players = make_table()                            # dealer is seat 0
    assert values(engine, players) == pytest.approx([1.0, 0.0, 0.2, 0.4, 0.6, 0.8])

def test_folded_player_changes_the_spread():
    engine, players = make_table()
    players[2].state = PlayerStates.OUT
    others = [p for p in players if p is not players[2]]
    assert values(engine, others) == pytest.approx([1.0, 0.0, 0.25, 0.5, 0.75])
    with pytest.raises(ValueError):
        position_value(engine.build_snapshot(players[2]))     # the folded one

def test_positions_rotate_with_the_dealer():
    engine, players = make_table()
    engine.finish_hand()                                      # dealer moves to seat 1
    assert values(engine, players) == pytest.approx([0.8, 1.0, 0.0, 0.2, 0.4, 0.6])
from strategy import opponent_names

def test_opponent_names_skips_me_and_folded_players():
    assert opponent_names(make_snap()) == ["A", "C"]
    assert opponent_names(make_snap(states=(ACTIVE, ACTIVE, OUT))) == ["A"]

def test_opponent_names_can_select_all_in_players():
    snap = make_snap(states=(ACTIVE, ACTIVE, ALL_IN))
    assert opponent_names(snap) == ["A"]
    assert opponent_names(snap, (ALL_IN,)) == ["C"]
    assert opponent_names(snap, (ACTIVE, ALL_IN)) == ["A", "C"]

def test_opponent_names_for_each_seat():
    assert opponent_names(make_snap(seat=0)) == ["B", "C"]
    assert opponent_names(make_snap(seat=2)) == ["A", "B"]