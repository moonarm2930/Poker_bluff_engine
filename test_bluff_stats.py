import dataclasses
import random
from math import sqrt

import pytest

from action import ActionType as T
from bluffing import decide_bluff
from bots import StrategyBot
from engine import PokerEngine
from game import play_hand
from opponent_model import OpponentTracker
from personality import DEFAULT_LINEUP, PERSONALITIES

ROUNDS = 4000
SCORE = 0.61        # opponents fold 60%: 0.4 * 0.4 (fold margin) + 0.3 * 1.0 (heads-up) + 0.3 * 0.5 (story)


class FakeTracker:
    def __init__(self, rates):
        self.rates = rates

    def fold_to_bet_rate(self, name):
        return self.rates[name]

def legal():
    return {"action_list": [T.CHECK, T.ALL_IN, T.BET], "min_bet": 20, "max_bet": 1000, "to_call": 0}

def firing_rate(personality, tracker, opponents=("A",), rounds=ROUNDS, seed=1, equity=0.0):
    rng = random.Random(seed)
    fired = sum(decide_bluff(equity, list(opponents), [], "Hero", "flop", 100, legal(),
                             personality, tracker, False, rng).fire for _ in range(rounds))
    return fired / rounds


# ------------------------------------------------ the exact scene
@pytest.mark.parametrize("name", DEFAULT_LINEUP)
def test_firing_rate_is_bluffiness_times_the_score(name):
    personality = PERSONALITIES[name]
    expected = personality.bluffiness * SCORE
    tolerance = 4 * sqrt(expected * (1 - expected) / ROUNDS) + 0.002
    rate = firing_rate(personality, FakeTracker({"A": 0.6}))
    assert rate == pytest.approx(expected, abs=tolerance)

def test_the_more_bluffy_personalities_bluff_more():
    rates = {n: firing_rate(PERSONALITIES[n], FakeTracker({"A": 0.6})) for n in DEFAULT_LINEUP}
    assert rates["Wildcard"] > rates["Shark"] > rates["Nitpick"]
    assert rates["Wildcard"] > rates["Dusty"] > rates["Callie"]
    assert rates["Wildcard"] > 2 * rates["Nitpick"]

def test_every_personality_bluffs_at_an_unknown_heads_up_opponent():
    # This is the test that fails without the half-pot cap.
    for name in DEFAULT_LINEUP:
        assert firing_rate(PERSONALITIES[name], OpponentTracker("Hero"), rounds=2000) > 0

def test_a_personality_that_never_bluffs_never_does():
    never = dataclasses.replace(PERSONALITIES["Wildcard"], bluffiness=0.0)
    assert firing_rate(never, FakeTracker({"A": 0.9}), rounds=500) == 0.0


# ------------------------------------------------ the opponents decide
def test_a_folder_is_bluffed_more_than_a_calling_station():
    Wildcard = PERSONALITIES["Wildcard"]
    assert firing_rate(Wildcard, FakeTracker({"A": 0.80})) > 0.30      # 0.6 * 0.73 = 0.438
    assert firing_rate(Wildcard, FakeTracker({"A": 0.13})) == 0.0      # EV is negative

@pytest.mark.parametrize("opponents, fires", [(1, True), (2, False), (3, False), (4, False)])
def test_bluffing_gets_harder_with_more_opponents(opponents, fires):
    names = [f"O{i}" for i in range(opponents)]
    tracker = FakeTracker({name: 0.6 for name in names})
    rate = firing_rate(PERSONALITIES["Wildcard"], tracker, opponents=names, rounds=500)
    assert (rate > 0) == fires

def test_a_hand_with_showdown_value_never_bluffs():
    rate = firing_rate(PERSONALITIES["Wildcard"], FakeTracker({"A": 0.9}), equity=0.6, rounds=300)
    assert rate == 0.0


# ------------------------------------------------ real games
def play_bots(bluffiness, hands, seed):
    rng = random.Random(seed)
    bots = [StrategyBot(name, 1000,
                        dataclasses.replace(PERSONALITIES[name], simulations=10, bluffiness=bluffiness),
                        random.Random(rng.random())) for name in DEFAULT_LINEUP]
    engine = PokerEngine(bots, 10, 20)
    for _ in range(hands):
        for bot in bots:
            bot.chips = 1000
        play_hand(engine)
    return bots

def test_bots_with_full_bluffiness_do_bluff_in_real_games():
    bots = play_bots(1.0, 150, seed=3)
    assert sum(bot.bluff_count for bot in bots) > 0

def test_bots_with_zero_bluffiness_never_bluff_in_real_games():
    bots = play_bots(0.0, 60, seed=3)
    assert sum(bot.bluff_count for bot in bots) == 0