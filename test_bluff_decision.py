import copy
import dataclasses
import random

import pytest

from action import ActionType as T
from bluffing import (BluffDecision, CALLED_EQUITY_FACTOR, DRAW_BONUS, MIN_EV_MARGIN,BLUFF_MAX_SIZE,
                      POST_FLOP, WEIGHT_FEW, WEIGHT_FOLD, WEIGHT_STORY, bluff_score,
                      decide_bluff, few_opponents_score, fold_margin_score,
                      required_fold_probability, story_score)
from opponent_model import OpponentTracker
from personality import Personality, PERSONALITIES


# ------------------------------------------------------------------ helpers
class FakeTracker:
    """Fold rates made up by the test, so every number can be worked out by hand."""
    def __init__(self, rates):
        self.rates = rates

    def fold_to_bet_rate(self, name):
        return self.rates[name]

class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value

class ExplodingRng:
    def random(self):
        raise AssertionError("the dice must not be rolled here")

def pers(**over):
    base = dict(name="T", tightness=0.05, aggression=0.5, bet_size=0.5,
                multiway_caution=0.02, bluffiness=1.0)
    base.update(over)
    return Personality(**base)

def legal(allowed=(T.CHECK, T.ALL_IN, T.BET), min_bet=20, max_bet=1000, to_call=0):
    return {"action_list": list(allowed), "min_bet": min_bet, "max_bet": max_bet, "to_call": to_call}

def log(name, kind, committed=0, to_call=0):
    return {"player": name, "action": kind, "chips_committed": committed, "to_call": to_call,
            "bet_to": committed, "street": "flop", "pot": 100}

def decide(equity=0.0, rates=None, history=(), street="flop", pot=100, lg=None,
           personality=None, draw=False, rng=None, me="Me"):
    """Default scene: heads-up, pot 100, nothing to call, one opponent folding 60% of the time,
    a hopeless hand, a bet of 50 (half the pot)."""
    rates = {"A": 0.6} if rates is None else rates
    return decide_bluff(equity, list(rates), list(history), me, street, pot,
                        lg or legal(), personality or pers(), FakeTracker(rates), draw,
                        rng or FixedRng(0.0))


# ------------------------------------------------------------------ the constants
def test_the_hand_calculations_assume_these_constants():
    assert CALLED_EQUITY_FACTOR == 0.75
    assert MIN_EV_MARGIN == 0.05
    assert (WEIGHT_FOLD, WEIGHT_FEW, WEIGHT_STORY) == (0.4, 0.3, 0.3)
    assert DRAW_BONUS == 0.15
    assert POST_FLOP == ("flop", "turn", "river")
    assert BLUFF_MAX_SIZE == 0.5

# ------------------------------------------------------------------ story_score
@pytest.mark.parametrize("history, expected", [
    ([], 0.5),
    ([log("A", T.RAISE, 60, 20)], 0.5),                            # only others acted
    ([log("Me", T.RAISE, 60, 20)], 1.0),
    ([log("Me", T.BET, 40)], 1.0),
    ([log("Me", T.CALL, 20, 20)], 0.0),
    ([log("Me", T.CHECK)], 0.0),
    ([log("Me", T.CALL, 20, 20), log("Me", T.BET, 40)], 0.5),
    ([log("Me", T.ALL_IN, 20, 20)], 0.0),                          # an all-in that only calls
    ([log("Me", T.ALL_IN, 300, 20)], 1.0),                         # an all-in raise
    ([log("Me", T.RAISE, 60, 20), log("A", T.FOLD, 0, 60), log("Me", T.CHECK)], 0.5),
])
def test_story_score(history, expected):
    assert story_score(history, "Me") == pytest.approx(expected)


# ------------------------------------------------------------------ few_opponents_score
@pytest.mark.parametrize("opponents, expected", [(1, 1.0), (2, 0.5), (4, 0.25), (5, 0.2)])
def test_few_opponents_score(opponents, expected):
    assert few_opponents_score(opponents) == pytest.approx(expected)

def test_few_opponents_score_needs_an_opponent():
    with pytest.raises(ValueError):
        few_opponents_score(0)


# ------------------------------------------------------------------ fold_margin_score
def test_fold_margin_is_zero_at_break_even_and_below():
    required = required_fold_probability(0.0, 50, 100)
    assert fold_margin_score(required, 0.0, 50, 100) == 0.0
    assert fold_margin_score(required - 0.1, 0.0, 50, 100) == 0.0
    assert fold_margin_score(0.0, 0.0, 50, 100) == 0.0

def test_fold_margin_is_one_when_they_always_fold():
    assert fold_margin_score(1.0, 0.0, 50, 100) == pytest.approx(1.0)

def test_fold_margin_values():
    assert fold_margin_score(0.6, 0.0, 50, 100) == pytest.approx(0.4)       # (0.6 - 1/3) / (2/3)
    assert fold_margin_score(0.2, 0.225, 50, 100) == pytest.approx(0.16)    # (0.2 - 5/105) / (100/105)

def test_fold_margin_grows_with_the_fold_chance():
    values = [fold_margin_score(f / 10, 0.0, 50, 100) for f in range(11)]
    assert values == sorted(values)


# ------------------------------------------------------------------ bluff_score
def test_bluff_score_weights():
    assert bluff_score(0.4, 1.0, 0.5, False) == pytest.approx(0.61)
    assert bluff_score(0.4, 1.0, 0.5, True) == pytest.approx(0.76)
    assert bluff_score(0.0, 0.0, 0.0, False) == 0.0
    assert bluff_score(0.0, 0.0, 0.0, True) == pytest.approx(0.15)
    assert bluff_score(1.0, 1.0, 1.0, False) == pytest.approx(1.0)

def test_bluff_score_is_capped_at_one():
    assert bluff_score(1.0, 1.0, 1.0, True) == 1.0

@pytest.mark.parametrize("args", [(1.1, 0.5, 0.5, False), (0.5, -0.1, 0.5, False), (0.5, 0.5, 2.0, True)])
def test_bluff_score_rejects_bad_input(args):
    with pytest.raises(ValueError):
        bluff_score(*args)


# ------------------------------------------------------------------ the base case, by hand
# pot 100, bet 50, fold 0.6, equity 0: EV = 0.6*100 - 0.4*50 = +40
# fold margin 0.4, few 1.0, story 0.5  ->  score 0.16 + 0.30 + 0.15 = 0.61
def test_base_case_is_a_pure_bluff():
    d = decide()
    assert d.fire is True
    assert d.kind == "pure bluff" and d.reason == "pure bluff"
    assert d.amount == 50
    assert d.fold_probability == pytest.approx(0.6)
    assert d.ev == pytest.approx(40.0)
    assert d.probability == pytest.approx(0.61)

def test_a_draw_makes_it_a_semi_bluff_with_a_bonus():
    d = decide(draw=True)
    assert d.kind == "semi-bluff" and d.reason == "semi-bluff"
    assert d.probability == pytest.approx(0.76)

def test_bluffiness_scales_the_probability():
    assert decide(personality=pers(bluffiness=0.5)).probability == pytest.approx(0.305)
    assert decide(personality=pers(bluffiness=0.1)).probability == pytest.approx(0.061)

def test_a_consistent_story_raises_the_probability():
    aggressive = [log("Me", T.RAISE, 60, 20), log("Me", T.BET, 40)]
    passive = [log("Me", T.CALL, 20, 20)]
    assert decide(history=aggressive).probability == pytest.approx(0.76)   # story 1.0
    assert decide(history=passive).probability == pytest.approx(0.46)      # story 0.0
    assert decide(history=[log("A", T.RAISE, 60, 20)]).probability == pytest.approx(0.61)  # others ignored


# ------------------------------------------------------------------ the dice
def test_fires_when_the_roll_is_below_the_probability():
    assert decide(rng=FixedRng(0.60)).fire is True
    assert decide(rng=FixedRng(0.0)).fire is True

def test_holds_back_when_the_roll_is_above_the_probability():
    d = decide(rng=FixedRng(0.62))
    assert d.fire is False
    assert d.reason == "held back by the dice"
    assert d.kind == "pure bluff"                       # what it would have been
    assert d.ev == pytest.approx(40.0) and d.probability == pytest.approx(0.61)

def test_the_long_run_frequency_matches_the_probability():
    rng = random.Random(1)
    fired = sum(decide(rng=rng).fire for _ in range(2000))
    assert fired / 2000 == pytest.approx(0.61, abs=0.05)

def test_same_seed_same_decisions():
    first = [decide(rng=random.Random(7)).fire for _ in range(5)]
    second = [decide(rng=random.Random(7)).fire for _ in range(5)]
    assert first == second


# ------------------------------------------------------------------ gate 1: is it a bluffing spot?
@pytest.mark.parametrize("street", ["flop", "turn", "river"])
def test_post_flop_streets_can_bluff(street):
    assert decide(street=street).fire is True

@pytest.mark.parametrize("street", ["preflop", "showdown", ""])
def test_other_streets_never_bluff(street):
    d = decide(street=street, rng=ExplodingRng())
    assert d.fire is False and "post-flop" in d.reason

def test_nobody_to_bluff():
    d = decide(rates={}, rng=ExplodingRng())
    assert d.fire is False and "nobody" in d.reason

@pytest.mark.parametrize("allowed, to_call", [
    ((T.FOLD, T.CALL, T.RAISE, T.ALL_IN), 30),          # facing a bet
    ((T.CHECK, T.ALL_IN, T.RAISE), 0),                  # the big blind option
    ((T.CHECK, T.ALL_IN), 0),                           # too short to bet
    ((), 0),
])
def test_cannot_bluff_when_betting_is_not_allowed(allowed, to_call):
    d = decide(lg=legal(allowed=allowed, to_call=to_call), rng=ExplodingRng())
    assert d.fire is False and "cannot bet" in d.reason

def test_a_personality_that_never_bluffs_never_rolls_the_dice():
    d = decide(personality=pers(bluffiness=0.0), rng=ExplodingRng())
    assert d.fire is False and "never bluffs" in d.reason


# ------------------------------------------------------------------ gate 2: showdown value
def test_a_hand_worth_its_fair_share_does_not_bluff():
    d = decide(equity=0.5, rng=ExplodingRng())          # heads-up: fair share is 0.5
    assert d.fire is False and "showdown value" in d.reason

def test_the_fair_share_shrinks_with_more_opponents():
    rates = {"A": 0.6, "B": 0.6}
    assert "showdown value" in decide(equity=0.34, rates=rates).reason    # fair share is 1/3
    assert "showdown value" not in decide(equity=0.33, rates=rates).reason

def test_a_hand_just_below_its_fair_share_is_considered():
    assert "showdown value" not in decide(equity=0.49).reason


# ------------------------------------------------------------------ gate 3: expected profit
def test_two_opponents_make_the_same_bluff_unprofitable():
    # fold chance 0.6 * 0.5 = 0.3, so EV = 30 - 35 = -5, below the margin of +5
    d = decide(rates={"A": 0.6, "B": 0.5}, rng=ExplodingRng())
    assert d.fire is False and "not enough folds" in d.reason
    assert d.fold_probability == pytest.approx(0.3)
    assert d.ev == pytest.approx(-5.0)

def test_a_semi_bluff_works_where_a_pure_bluff_does_not():
    rates = {"A": 0.2}
    pure = decide(equity=0.0, rates=rates, draw=False)               # EV = 20 - 40 = -20
    semi = decide(equity=0.3, rates=rates, draw=True)                # called: 0.225*200-50 = -5; EV = 20 - 4 = +16
    assert pure.fire is False and "not enough folds" in pure.reason
    assert pure.ev == pytest.approx(-20.0)
    assert semi.fire is True and semi.kind == "semi-bluff"
    assert semi.ev == pytest.approx(16.0)
    assert semi.probability == pytest.approx(0.664)                  # 0.064 + 0.30 + 0.15 + 0.15 draw

def test_it_fires_exactly_when_the_expected_profit_clears_the_margin():
    fires = []
    for step in range(11):
        d = decide(rates={"A": step / 10})
        assert d.fire == (d.ev > MIN_EV_MARGIN * 100)
        fires.append(d.fire)
    assert fires == sorted(fires)                       # more folds never make it less willing
    assert fires[0] is False and fires[-1] is True

def test_a_bluff_with_negative_expected_value_never_happens():
    for rate in (0.0, 0.1, 0.2, 0.3):
        for equity in (0.0, 0.1):
            for bluffiness in (0.5, 1.0):
                d = decide(equity=equity, rates={"A": rate}, personality=pers(bluffiness=bluffiness))
                if d.fire:
                    assert d.ev > MIN_EV_MARGIN * 100


# ------------------------------------------------------------------ sizing
@pytest.mark.parametrize("pot, legal_kwargs, bet_size, expected", [
    (100, {}, 0.5, 50),
    (100, {}, 0.3, 30),                     # a smaller personality keeps its smaller size
    (10, {}, 0.5, 20),                      # too small: raised to the minimum bet
    (100, {"max_bet": 30}, 0.5, 30),        # more than I have: cut to my chips
    (100, {}, 1.0, 50),                     # big-betting personalities still bluff small
    (100, {}, 2.0, 50),
])
def test_bet_size(pot, legal_kwargs, bet_size, expected):
    d = decide(pot=pot, lg=legal(**legal_kwargs), personality=pers(bet_size=bet_size))
    assert d.fire is True
    assert d.amount == expected
def test_a_bluff_is_never_bigger_than_half_the_pot():
    for bet_size in (0.5, 0.75, 1.0, 2.0):
        d = decide(pot=200, personality=pers(bet_size=bet_size))
        assert d.fire is True and d.amount == 100
def test_the_amount_is_always_inside_the_legal_limits():
    for pot in (5, 30, 100, 700):
        for bet_size in (0.3, 0.5, 1.0, 2.0):
            d = decide(pot=pot, lg=legal(min_bet=20, max_bet=300), personality=pers(bet_size=bet_size))
            if d.amount:
                assert 20 <= d.amount <= 300


# ------------------------------------------------------------------ the real tracker
def seen_folding(times, kind=T.FOLD):
    entries = [{"player": "A", "action": kind, "chips_committed": 0 if kind == T.FOLD else 30,
                "bet_to": 0, "street": "flop", "to_call": 30, "pot": 100} for _ in range(times)]
    tracker = OpponentTracker("Me")
    tracker.observe({"hand_number": 1, "previous_history": [], "action_history": entries})
    return tracker

def run(tracker):
    return decide_bluff(0.0, ["A"], [], "Me", "flop", 100, legal(), pers(), tracker, False, FixedRng(0.0))

def test_an_unknown_opponent_is_judged_by_the_prior():
    d = run(OpponentTracker("Me"))
    assert d.fold_probability == pytest.approx(0.4)     # the prior; EV = 40 - 30 = +10
    assert d.fire is True

def test_a_folder_makes_bluffing_more_attractive():
    learned = run(seen_folding(10))                     # 10 folds in 10 bets: (10 + 2) / 15 = 0.8
    prior = run(OpponentTracker("Me"))
    assert learned.fold_probability == pytest.approx(0.8)
    assert learned.probability == pytest.approx(0.73)   # 0.4*0.7 + 0.3 + 0.15
    assert learned.probability > prior.probability

def test_a_calling_station_stops_the_bluff():
    d = run(seen_folding(10, kind=T.CALL))              # never folds: (0 + 2) / 15 = 0.133
    assert d.fire is False and "not enough folds" in d.reason
    assert d.ev < 0


# ------------------------------------------------------------------ housekeeping
def test_the_decision_is_frozen():
    d = decide()
    with pytest.raises(dataclasses.FrozenInstanceError):
        d.fire = False

def test_the_history_is_not_modified():
    history = [log("Me", T.RAISE, 60, 20), log("A", T.CALL, 60, 60)]
    before = copy.deepcopy(history)
    decide(history=history)
    assert history == before

def test_every_decision_explains_itself():
    scenes = [dict(), dict(street="preflop"), dict(rates={}), dict(equity=0.6),
              dict(rates={"A": 0.6, "B": 0.5}), dict(rng=FixedRng(0.99)),
              dict(personality=pers(bluffiness=0.0)), dict(lg=legal(allowed=(T.CHECK,)))]
    for scene in scenes:
        d = decide(**scene)
        assert isinstance(d, BluffDecision)
        assert isinstance(d.reason, str) and d.reason

def test_every_preset_can_be_used():
    for preset in PERSONALITIES.values():
        d = decide(personality=preset)
        assert isinstance(d.fire, bool)