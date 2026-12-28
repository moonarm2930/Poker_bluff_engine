import random
import pytest
from action import Action, ActionType
from engine import PokerEngine
from player import Player, PlayerStates
from bots import CallBot
from game import play_hand, play_session, play_street, resolve_hand

SB, BB = 20, 30


# ---------------------------------------------------------------- helpers
def make_engine(chips, bot_class=Player):
    players = [bot_class(f"P{i}", c) for i, c in enumerate(chips)]
    return PokerEngine(players, SB, BB), players


def total(engine):
    return sum(p.chips for p in engine.players) + engine.pot


def act(engine, action_type, amount=None):
    """Apply an action for whoever is first in players_to_act."""
    player = engine.players_to_act[0]
    engine.apply_action(player, Action(action_type, amount))
    return player


class AllInBot(Player):
    def get_action(self, snapshot):
        return Action(ActionType.ALL_IN)


class ChaosBot(Player):
    """Picks a random LEGAL action (never reads other players' cards)."""
    def get_action(self, snapshot):
        legal = snapshot["legal_actions"]
        actions = legal["action_list"]
        weights = [1 if action == ActionType.ALL_IN else 5 for action in actions]
        chosen = random.choices(actions, weights=weights, k=1)[0]
        if chosen == ActionType.RAISE:
            return Action(chosen, random.randint(legal["min_raise"], legal["max_raise"]))
        if chosen == ActionType.BET:
            return Action(chosen, random.randint(BB, self.chips))
        return Action(chosen)


def funded(engine):
    return [p for p in engine.players if p.chips > 0]


# ------------------------------------------------ 1F: busted players
def test_broke_player_marked_out_and_gets_no_cards():
    engine, players = make_engine([1000, 0, 1000, 1000, 1000, 1000])
    engine.start_hand()
    assert players[1].state == PlayerStates.OUT
    assert players[1].hand == []
    for i in (0, 2, 3, 4, 5):
        assert len(players[i].hand) == 2


def test_blinds_and_action_order_skip_broke_player():
    engine, players = make_engine([1000, 0, 1000, 1000, 1000, 1000])
    engine.start_hand()
    assert (engine.small_blind_position, engine.big_blind_position) == (2, 3)
    assert players[1] not in engine.players_to_act
    assert engine.players_to_act[0] is players[4]


def test_next_active_seat_helper():
    engine, players = make_engine([1000] * 6)
    assert engine.get_blind_positions() == (1, 2)
    players[1].state = PlayerStates.OUT
    assert engine.get_blind_positions() == (2, 3)
    players[2].state = PlayerStates.OUT
    assert engine.get_blind_positions() == (3, 4)


def test_dealer_out_still_gives_valid_blinds():
    engine, players = make_engine([1000] * 6)
    players[0].state = PlayerStates.OUT
    assert engine.get_blind_positions() == (1, 2)


def test_all_out_raises():
    engine, players = make_engine([1000] * 6)
    for p in players:
        p.state = PlayerStates.OUT
    with pytest.raises(ValueError):
        engine.next_active_seat(0)


def test_hand_with_three_broke_players_conserves_chips():
    engine, players = make_engine([1000, 0, 1000, 0, 1000, 0], CallBot)
    play_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in players) == 3000


def test_heads_up_two_funded_players_runs():
    engine, players = make_engine([1000, 0, 0, 1000, 0, 0], CallBot)
    play_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in players) == 2000


def test_session_stops_with_one_funded_player():
    engine, players = make_engine([1000, 0, 0, 0, 0, 0], CallBot)
    assert play_session(engine, 3) == []


def test_session_plays_with_two_funded_players():
    # Needs play_session to stop on "fewer than 2 funded", not "anyone at 0".
    engine, players = make_engine([1000, 0, 0, 1000, 0, 0], CallBot)
    assert len(play_session(engine, 3)) == 3


# ------------------------------------------------ 2A: big blind option
def test_bb_option_check_ends_round():
    engine, players = make_engine([1000] * 3)
    engine.start_hand()
    act(engine, ActionType.CALL)
    act(engine, ActionType.CALL)
    assert engine.players_to_act == [players[2]]
    legal = engine.get_legal_actions(players[2])
    assert legal["to_call"] == 0
    assert ActionType.CHECK in legal["action_list"]
    assert ActionType.RAISE in legal["action_list"]
    assert ActionType.BET not in legal["action_list"]
    act(engine, ActionType.CHECK)
    assert engine.players_to_act == []


def test_bb_option_raise_reopens_action():
    engine, players = make_engine([1000] * 3)
    engine.start_hand()
    act(engine, ActionType.CALL)
    act(engine, ActionType.CALL)
    act(engine, ActionType.RAISE, 30)
    assert engine.players_to_act == [players[0], players[1]]
    assert total(engine) == 3000


# ------------------------------------------------ 2B: short all-in call
def test_short_all_in_call():
    engine, players = make_engine([1000, 50, 1000])
    p0, p1, p2 = players
    engine.start_hand()
    act(engine, ActionType.RAISE, 100)          # p0 raises to 130
    assert engine.players_to_act[0] is p1
    act(engine, ActionType.CALL)                # p1 only has 30 left
    assert p1.chips == 0
    assert p1.state == PlayerStates.ALL_IN
    assert p1.current_bet == 50
    assert engine.pot == 210
    assert p1 not in engine.players_to_act
    act(engine, ActionType.CALL)                # p2 calls normally
    assert engine.players_to_act == []
    assert total(engine) == 2050


# ------------------------------------------------ 2C: short all-in raise
def test_short_all_in_raise_keeps_min_raise():
    engine, players = make_engine([1000, 170, 1000])
    p0, p1, p2 = players
    engine.start_hand()
    act(engine, ActionType.RAISE, 100)          # min raise is now 100
    assert engine.last_raise_size == 100
    act(engine, ActionType.ALL_IN)              # p1: raise of only 40
    assert p1.chips == 0
    assert p1.state == PlayerStates.ALL_IN
    assert engine.last_raise_size == 100        # not lowered
    assert engine.players_to_act == [p2, p0]
    assert total(engine) == 2170


# ------------------------------------------------ 2D: one ACTIVE, rest all-in
def test_one_active_player_no_betting_on_later_streets():
    engine, players = make_engine([1000, 1000, 5000, 1000])
    p0, p1, p2, p3 = players
    engine.start_hand()
    act(engine, ActionType.ALL_IN)              # p3
    act(engine, ActionType.ALL_IN)              # p0 (calls all-in)
    act(engine, ActionType.FOLD)                # p1
    act(engine, ActionType.CALL)                # p2 stays ACTIVE with chips
    assert engine.players_to_act == []
    assert p2.state == PlayerStates.ACTIVE
    assert p0.state == p3.state == PlayerStates.ALL_IN

    for name, n in (("flop", 3), ("turn", 1), ("river", 1)):
        play_street(engine, name, n)
    assert all(e["street"] not in ("flop", "turn", "river")
               for e in engine.action_history)
    assert len(engine.community_cards) == 5

    resolve_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in players) == 8000


# ------------------------------------------------ 2E: fold to the big blind
def test_everyone_folds_to_big_blind():
    engine, players = make_engine([1000] * 3)
    p0, p1, p2 = players
    engine.start_hand()
    act(engine, ActionType.FOLD)
    act(engine, ActionType.FOLD)
    assert engine.is_hand_over_early()
    result = resolve_hand(engine)
    assert result["showdown"] is False
    assert result["winners"] == [p2]
    assert (p0.chips, p1.chips, p2.chips) == (1000, 980, 1020)
    assert engine.community_cards == []


# ------------------------------------------------ 2F: everyone all-in
def test_everyone_all_in_preflop():
    engine, players = make_engine([1000] * 3, AllInBot)
    result = play_hand(engine)
    assert result["showdown"] is True
    assert len(engine.community_cards) == 5
    assert engine.pot == 0
    # No side pots: the winner may collect more than they put in.
    assert sum(p.chips for p in players) == 3000


# ------------------------------------------------ 2G: short blinds
@pytest.mark.parametrize("chips, short_seat", [
    ([1000, 10, 1000], 1),   # short small blind
    ([1000, 1000, 10], 2),   # short big blind
])
def test_short_blind_goes_all_in_and_hand_finishes(chips, short_seat):
    engine, players = make_engine(chips, CallBot)
    engine.start_hand()
    short = players[short_seat]
    assert short.state == PlayerStates.ALL_IN
    assert short.chips == 0
    assert engine.pot == sum(p.current_bet for p in players)
    # restart cleanly and play the whole hand
    engine2, players2 = make_engine(chips, CallBot)
    play_hand(engine2)
    assert engine2.pot == 0
    assert sum(p.chips for p in players2) == sum(chips)


# ------------------------------------------------ 2H: dealer rotation + busts
def test_dealer_moves_one_seat_and_blinds_are_playable():
    random.seed(7)
    engine, players = make_engine([300] * 6, ChaosBot)
    for hand_num in range(1, 200):
        if len(funded(engine)) < 2:
            break
        before = engine.dealer_position
        had_chips = [p.chips > 0 for p in players]
        play_hand(engine)
        assert engine.dealer_position == (before + 1) % 6, f"hand {hand_num}"
        assert engine.small_blind_position != engine.big_blind_position
        assert had_chips[engine.small_blind_position], f"hand {hand_num}"
        assert had_chips[engine.big_blind_position], f"hand {hand_num}"


# ------------------------------------------------ Step 1: stress runs
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("chips", [
    [100_000] * 6,
    [300] * 6,
    [40, 40, 5000, 5000, 5000, 5000],
])
def test_chaos_stress(chips, seed):
    random.seed(seed)
    engine, players = make_engine(chips, ChaosBot)
    start_total = sum(chips)
    counts = {t: 0 for t in ActionType}
    games_finished = 0
    for hand_num in range(1, 1001):
        if len(funded(engine)) < 2:          # game over: start a new one
            for p, c in zip(players, chips):
                p.chips = c
            games_finished += 1
        play_hand(engine)
        msg = f"seed={seed} chips={chips} hand={hand_num}"
        assert engine.pot == 0, msg
        assert sum(p.chips for p in players) == start_total, msg
        assert all(p.chips >= 0 for p in players), msg
        for entry in engine.action_history:
            counts[entry["action"]] += 1
    assert games_finished >= 1, f"no bust-outs happened (seed={seed})"
    assert counts[ActionType.RAISE] + counts[ActionType.ALL_IN] > 0