import copy
import random

import pytest

import bots
from action import ActionType as T
from bluffing import REASON_UNPROFITABLE
from bots import StrategyBot
from helper import hand
from personality import Personality
from player import PlayerStates

ACTIVE, ALL_IN = PlayerStates.ACTIVE, PlayerStates.ALL_IN
BET_SPOT = (T.CHECK, T.ALL_IN, T.BET)
FACING = (T.FOLD, T.CALL, T.RAISE, T.ALL_IN)

PERS = Personality("T", 0.05, 0.0, 0.5, 0.02, bluffiness=1.0)


class Dice:
    """Only random() is used by the decisions, because win_probability is replaced."""
    def __init__(self, value):
        self.value = value
    def random(self):
        return self.value


def entry(name, kind, committed=0, to_call=0, street="flop"):
    return {"player": name, "action": kind, "chips_committed": committed, "bet_to": committed,
            "street": street, "to_call": to_call, "pot": 100}

def spot(hole="7D 2C", board="KS 9H 4C", opponent=ACTIVE, history=(), pot=100, to_call=0,
         allowed=BET_SPOT, hand_number=1, street="flop"):
    return {
        "seat": 0, "dealer_position": 0, "hand": hand(hole), "community_cards": hand(board),
        "street": street, "pot_size": pot, "to_call": to_call, "highest_bet": to_call,
        "hand_number": hand_number, "action_history": list(history), "previous_history": [],
        "players_data": {"Hero": {"position": 0, "state": ACTIVE},
                         "A": {"position": 1, "state": opponent}},
        "legal_actions": {"action_list": list(allowed), "to_call": to_call, "min_raise": 20,
                          "max_raise": 980, "min_bet": 20, "max_bet": 1000},
    }

@pytest.fixture
def make_bot(monkeypatch):
    def build(equity, dice=0.0, personality=PERS):
        monkeypatch.setattr(bots, "win_probability", lambda *args, **kwargs: equity)
        return StrategyBot("Hero", 1000, personality, Dice(dice))
    return build


# ------------------------------------------------ a fresh bot
def test_a_fresh_bot_has_empty_memory(make_bot):
    bot = make_bot(0.0)
    assert bot.bluff_hand is None and bot.bluff_count == 0
    assert bot.last_reason == "" and bot.last_decision is None
    assert bot.tracker.my_name == "Hero"


# ------------------------------------------------ Step 7: bluffing
def test_pure_bluff_when_checked_to_with_a_hopeless_hand(make_bot):
    # EV = 0.4*100 - 0.6*50 = +10 (clears the +5 margin); the dice roll 0.0 fires
    bot = make_bot(0.0)
    action = bot.get_action(spot())
    assert (action.action_type, action.amount) == (T.BET, 50)
    assert bot.last_reason == "pure bluff"
    assert bot.bluff_count == 1 and bot.bluff_hand == 1
    assert bot.last_decision.ev == pytest.approx(10.0)

def test_semi_bluff_with_a_flush_draw(make_bot):
    bot = make_bot(0.3)                                     # EV = 40 + 0.6 * (0.225*200 - 50) = +37
    action = bot.get_action(spot(hole="AS KS", board="2S 7S 9D"))
    assert action.action_type == T.BET
    assert bot.last_reason == "semi-bluff"
    assert bot.last_decision.ev == pytest.approx(37.0)

def test_the_dice_can_hold_a_bluff_back(make_bot):
    bot = make_bot(0.0, dice=0.99)
    action = bot.get_action(spot())
    assert action.action_type == T.CHECK
    assert bot.last_reason == "check (bluff held back)"
    assert bot.bluff_count == 0 and bot.bluff_hand is None

def test_a_personality_that_never_bluffs_just_checks(make_bot):
    bot = make_bot(0.0, personality=Personality("T", 0.05, 0.0, 0.5, 0.02, bluffiness=0.0))
    assert bot.get_action(spot()).action_type == T.CHECK
    assert bot.last_reason == "check"

def test_no_bluff_before_the_flop(make_bot):
    bot = make_bot(0.0)
    assert bot.get_action(spot(street="preflop", board="")).action_type == T.CHECK

def test_no_bluff_into_an_all_in_opponent(make_bot):
    bot = make_bot(0.0)
    assert bot.get_action(spot(opponent=ALL_IN)).action_type == T.CHECK
    assert bot.last_decision is None

def test_no_bluff_when_facing_a_bet(make_bot):
    bot = make_bot(0.05)
    assert bot.get_action(spot(to_call=30, allowed=FACING)).action_type == T.FOLD
    assert bot.last_reason == "fold"

def test_a_hand_with_showdown_value_does_not_bluff(make_bot):
    bot = make_bot(0.6)
    assert bot.get_action(spot()).action_type == T.CHECK
    assert bot.last_decision.reason == "hand has showdown value"
    assert bot.last_reason == "check"


# ------------------------------------------------ Step 7: learning from the others
def test_the_bot_reads_the_public_history_once(make_bot):
    calls = [entry("A", T.CALL, 30, 30) for _ in range(3)]
    bot = make_bot(0.0)
    snapshot = spot(history=calls)
    bot.get_action(snapshot)
    bot.get_action(snapshot)
    assert bot.tracker.stats["A"].faced_bet == 3

def test_an_opponent_who_never_folds_stops_the_bluff(make_bot):
    calls = [entry("A", T.CALL, 30, 30) for _ in range(10)]    # fold estimate (0+2)/15 = 0.133
    bot = make_bot(0.0)
    action = bot.get_action(spot(history=calls))
    assert action.action_type == T.CHECK
    assert bot.last_decision.reason == REASON_UNPROFITABLE
    assert bot.last_reason == "check"

def test_an_opponent_who_always_folds_invites_the_bluff(make_bot):
    folds = [entry("A", T.FOLD, 0, 30) for _ in range(10)]     # (10+2)/15 = 0.8
    bot = make_bot(0.0)
    assert bot.get_action(spot(history=folds)).action_type == T.BET
    assert bot.last_decision.fold_probability == pytest.approx(0.8)


# ------------------------------------------------ Step 8: giving up
MY_BET = entry("Hero", T.BET, 50)
CALLED = entry("A", T.CALL, 50, 50)

def test_calling_my_bluff_changes_my_mind(make_bot):
    unanswered = make_bot(0.0)
    answered = make_bot(0.0)
    for bot in (unanswered, answered):
        bot.bluff_hand = 1                                      # both bluffed on the flop
    a = unanswered.get_action(spot(street="turn", history=[MY_BET]))
    b = answered.get_action(spot(street="turn", history=[MY_BET, CALLED]))
    assert a.action_type == T.BET and unanswered.last_reason == "pure bluff"
    assert b.action_type == T.CHECK and answered.last_reason == "gave up the bluff"
    assert answered.last_decision.ev == pytest.approx(-30.0)    # 13.33 - 43.33

def test_a_real_draw_keeps_firing_after_being_called(make_bot):
    bot = make_bot(0.3)
    bot.bluff_hand = 1
    action = bot.get_action(spot(hole="AS KS", board="2S 7S 9D", street="turn", history=[MY_BET, CALLED]))
    assert action.action_type == T.BET
    assert bot.last_reason == "semi-bluff"
    assert bot.last_decision.ev == pytest.approx(9.0)           # 13.33 + 0.867 * (-5)

def test_folding_to_a_raise_after_bluffing_is_called_abandoning(make_bot):
    raised = entry("A", T.RAISE, 110, 50)
    bot = make_bot(0.05)
    bot.bluff_hand = 1
    action = bot.get_action(spot(street="turn", to_call=60, pot=160, allowed=FACING,
                                 history=[MY_BET, raised]))
    assert action.action_type == T.FOLD
    assert bot.last_reason == "abandoned bluff"

def test_the_same_fold_without_a_bluff_is_just_a_fold(make_bot):
    bot = make_bot(0.05)
    action = bot.get_action(spot(street="turn", to_call=60, pot=160, allowed=FACING))
    assert action.action_type == T.FOLD
    assert bot.last_reason == "fold"

def test_a_new_hand_forgets_the_bluff(make_bot):
    bot = make_bot(0.05)
    bot.bluff_hand = 1
    bot.get_action(spot(hand_number=2, to_call=60, pot=160, allowed=FACING))
    assert bot.last_reason == "fold"

def test_a_better_hand_after_a_bluff_is_not_giving_up(make_bot):
    bot = make_bot(0.6)
    bot.bluff_hand = 1
    bot.get_action(spot(street="river", history=[MY_BET, CALLED]))
    assert bot.last_reason == "check"


# ------------------------------------------------ explanations of the normal actions
@pytest.mark.parametrize("equity, aggression, kwargs, action_type, reason", [
    (0.05, 0.0, dict(to_call=30, allowed=FACING), T.FOLD, "fold"),
    (0.40, 0.0, dict(to_call=30, allowed=FACING), T.CALL, "call"),
    (0.90, 1.0, dict(to_call=30, allowed=FACING), T.RAISE, "raise"),
    (0.90, 1.0, dict(), T.BET, "value bet"),
    (0.60, 0.0, dict(), T.CHECK, "check"),
])
def test_reasons_for_ordinary_decisions(make_bot, equity, aggression, kwargs, action_type, reason):
    bot = make_bot(equity, personality=Personality("T", 0.05, aggression, 0.5, 0.02, bluffiness=1.0))
    assert bot.get_action(spot(**kwargs)).action_type == action_type
    assert bot.last_reason == reason

def test_the_bot_remembers_its_equity(make_bot):
    bot = make_bot(0.37)
    bot.get_action(spot())
    assert bot.last_equity == 0.37

def test_the_snapshot_is_not_modified(make_bot):
    bot = make_bot(0.0)
    snapshot = spot(history=[MY_BET, CALLED])
    before = copy.deepcopy(snapshot)
    bot.get_action(snapshot)
    assert snapshot == before

def test_reasons_are_always_filled_in(make_bot):
    for equity in (0.0, 0.3, 0.6, 0.95):
        for dice in (0.0, 0.99):
            bot = make_bot(equity, dice=dice)
            bot.get_action(spot())
            assert isinstance(bot.last_reason, str) and bot.last_reason
