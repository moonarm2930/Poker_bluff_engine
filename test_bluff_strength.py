import pytest

from action import ActionType as T
from bluffing import (STRENGTH_FACTOR, ShownStrength, decide_bluff,
                      opponents_who_showed_strength, REASON_UNPROFITABLE)
from personality import Personality


def log(name, kind, committed=0, to_call=0, street="flop"):
    return {"player": name, "action": kind, "chips_committed": committed, "to_call": to_call,
            "bet_to": committed, "street": street, "pot": 100}

class FakeTracker:
    def __init__(self, rates):
        self.rates = rates
    def fold_to_bet_rate(self, name):
        return self.rates[name]

class FixedRng:
    def random(self):
        return 0.0

def legal():
    return {"action_list": [T.CHECK, T.ALL_IN, T.BET], "min_bet": 20, "max_bet": 1000, "to_call": 0}

ME = "Hero"


# ------------------------------------------------ opponents_who_showed_strength
@pytest.mark.parametrize("history, expected", [
    ([], set()),
    ([log(ME, T.BET, 50), log("A", T.CALL, 50, 50)], {"A"}),                     # A called my bet
    ([log(ME, T.BET, 50), log("A", T.FOLD, 0, 50)], set()),                      # A folded
    ([log(ME, T.BET, 50), log("A", T.RAISE, 150, 50)], {"A"}),                   # A raised me
    ([log(ME, T.BET, 50), log("A", T.ALL_IN, 30, 50)], {"A"}),                   # a short all-in call
    ([log(ME, T.RAISE, 80, 30), log("A", T.CALL, 80, 80)], {"A"}),               # my raise counts too
    ([log(ME, T.BET, 50), log("A", T.CHECK, 0, 0)], set()),                      # chips in is required
    ([log(ME, T.CHECK), log("A", T.BET, 40)], set()),                            # I did not bet
    ([log(ME, T.CALL, 30, 30), log("A", T.RAISE, 90, 60)], set()),               # my call is not a bet
    ([log("A", T.CALL, 20, 20, street="preflop"), log(ME, T.BET, 50)], set()),   # A acted earlier
    ([log(ME, T.BET, 50), log("A", T.FOLD, 0, 50), log("B", T.CALL, 50, 50, street="turn")], set()),
    ([log(ME, T.BET, 50, street="flop"), log("A", T.FOLD, 0, 50, street="flop"),
      log(ME, T.BET, 80, street="turn"), log("B", T.CALL, 80, 80, street="turn")], {"B"}),
    ([log(ME, T.BET, 50), log("A", T.CALL, 50, 50), log("B", T.CALL, 50, 50)], {"A", "B"}),
])
def test_opponents_who_showed_strength(history, expected):
    assert opponents_who_showed_strength(history, ME) == expected

def test_my_own_name_is_never_in_the_result():
    history = [log(ME, T.BET, 50), log(ME, T.RAISE, 100, 50)]
    assert ME not in opponents_who_showed_strength(history, ME)

def test_the_history_is_not_modified():
    history = [log(ME, T.BET, 50), log("A", T.CALL, 50, 50)]
    before = [dict(e) for e in history]
    opponents_who_showed_strength(history, ME)
    assert history == before


# ------------------------------------------------ ShownStrength
def test_the_factor_constant():
    assert STRENGTH_FACTOR == 0.4

def test_a_strong_opponent_folds_less():
    view = ShownStrength(FakeTracker({"A": 0.6, "B": 0.6}), {"A"})
    assert view.fold_to_bet_rate("A") == pytest.approx(0.24)
    assert view.fold_to_bet_rate("B") == pytest.approx(0.6)

def test_nobody_strong_changes_nothing():
    view = ShownStrength(FakeTracker({"A": 0.6}), set())
    assert view.fold_to_bet_rate("A") == pytest.approx(0.6)

def test_a_custom_factor():
    view = ShownStrength(FakeTracker({"A": 0.5}), ["A"], factor=0.5)
    assert view.fold_to_bet_rate("A") == pytest.approx(0.25)

@pytest.mark.parametrize("factor", [-0.1, 1.1])
def test_a_bad_factor_raises(factor):
    with pytest.raises(ValueError):
        ShownStrength(FakeTracker({}), set(), factor=factor)

def test_the_rate_never_leaves_the_probability_range():
    for rate in (0.0, 0.3, 1.0):
        assert 0.0 <= ShownStrength(FakeTracker({"A": rate}), {"A"}).fold_to_bet_rate("A") <= 1.0


# ------------------------------------------------ the decision changes when an opponent calls me
def run(tracker):
    personality = Personality("T", 0.05, 0.5, 0.5, 0.02, bluffiness=1.0)
    return decide_bluff(0.0, ["A"], [], ME, "flop", 100, legal(), personality, tracker, False, FixedRng())

def test_a_bluff_that_works_stops_working_after_the_opponent_called():
    tracker = FakeTracker({"A": 0.6})
    before = run(tracker)                                       # EV = 60 - 20 = +40
    after = run(ShownStrength(tracker, {"A"}))                  # EV = 24 - 38 = -14
    assert before.fire is True and before.ev == pytest.approx(40.0)
    assert after.fire is False and after.reason == REASON_UNPROFITABLE
    assert after.ev == pytest.approx(-14.0)
    assert after.fold_probability == pytest.approx(0.24)

def test_a_strong_opponent_matters_only_for_that_opponent():
    tracker = FakeTracker({"A": 0.6})
    assert run(ShownStrength(tracker, {"Somebody Else"})).fire is True