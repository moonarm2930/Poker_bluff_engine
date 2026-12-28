import pathlib
import pytest
import bluffing
from bluffing import (MAX_FOLD, MIN_FOLD, adjust_for_size, bluff_ev, break_even_fold,combined_fold_probability, is_profitable_bluff, pure_bluff_ev,required_fold_probability)
from opponent_model import OpponentTracker


class FakeTracker:
    """A tracker with made-up fold rates, so every number can be worked out by hand."""
    def __init__(self, rates):
        self.rates = rates

    def fold_to_bet_rate(self, name):
        return self.rates[name]


# ------------------------------------------------ break_even_fold
@pytest.mark.parametrize("bet, pot, expected", [
    (60, 100, 0.375),
    (100, 100, 0.5),
    (50, 100, 1 / 3),
    (1, 1, 0.5),
    (50, 0, 1.0),            # a bet into an empty pot needs everyone to fold
])
def test_break_even_fold(bet, pot, expected):
    assert break_even_fold(bet, pot) == pytest.approx(expected)

def test_a_bigger_bet_needs_more_folds():
    assert break_even_fold(200, 100) > break_even_fold(100, 100) > break_even_fold(50, 100)

@pytest.mark.parametrize("bet, pot", [(0, 100), (-5, 100), (50, -1)])
def test_break_even_rejects_bad_money(bet, pot):
    with pytest.raises(ValueError):
        break_even_fold(bet, pot)


# ------------------------------------------------ adjust_for_size
@pytest.mark.parametrize("fold, bet, pot, expected", [
    (0.5, 50, 100, 0.5),                 # half the pot: the stats apply unchanged
    (0.5, 100, 100, 0.575),              # pot-sized: +0.15 * 0.5
    (0.5, 25, 100, 0.4625),              # quarter pot: 0.15 * -0.25
    (0.4, 10, 0, 0.475),                 # an empty pot counts as a ratio of 1
])
def test_adjust_for_size(fold, bet, pot, expected):
    assert adjust_for_size(fold, bet, pot) == pytest.approx(expected)

def test_adjust_is_capped_at_both_ends():
    assert adjust_for_size(0.97, 400, 100) == MAX_FOLD
    assert adjust_for_size(0.01, 1, 1000) == MIN_FOLD
    assert adjust_for_size(0.0, 50, 100) == MIN_FOLD
    assert adjust_for_size(1.0, 50, 100) == MAX_FOLD

def test_a_bigger_bet_never_lowers_the_fold_chance():
    values = [adjust_for_size(0.5, bet, 100) for bet in (10, 25, 50, 100, 200, 400)]
    assert values == sorted(values)

def test_adjust_rejects_bad_input():
    with pytest.raises(ValueError):
        adjust_for_size(1.5, 50, 100)
    with pytest.raises(ValueError):
        adjust_for_size(0.5, 0, 100)


# ------------------------------------------------ combined_fold_probability
RATES = FakeTracker({"A": 0.5, "B": 0.4})

def test_one_opponent():
    assert combined_fold_probability(RATES, ["A"], 50, 100) == pytest.approx(0.5)

def test_two_opponents_multiply():
    assert combined_fold_probability(RATES, ["A", "B"], 50, 100) == pytest.approx(0.2)

def test_the_size_adjustment_applies_to_each_opponent():
    assert combined_fold_probability(RATES, ["A", "B"], 100, 100) == pytest.approx(0.575 * 0.475)

def test_more_opponents_make_a_bluff_harder():
    one = combined_fold_probability(RATES, ["A"], 50, 100)
    two = combined_fold_probability(RATES, ["A", "B"], 50, 100)
    assert two < one

def test_no_opponents_means_everyone_folds():
    assert combined_fold_probability(RATES, [], 50, 100) == 1.0

def test_with_the_real_tracker_and_no_data_it_uses_the_priors():
    tracker = OpponentTracker("Me")
    assert combined_fold_probability(tracker, ["X", "Y"], 50, 100) == pytest.approx(0.4 * 0.4)


# ------------------------------------------------ bluff_ev: numbers worked out by hand
@pytest.mark.parametrize("fold, equity, bet, pot, expected", [
    (0.5, 0.0, 60, 100, 20.0),       # 50 - 30
    (0.375, 0.0, 60, 100, 0.0),      # exactly break-even
    (0.2, 0.35, 60, 100, 33.6),      # semi-bluff: 20 + 0.8 * (77 - 60)
    (0.2, 0.0, 60, 100, -28.0),      # 20 - 48
    (0.0, 0.0, 60, 100, -60.0),      # always called, never wins
    (1.0, 0.0, 60, 100, 100.0),      # always folds: win the pot
    (0.0, 1.0, 60, 100, 160.0),      # always called but always wins: 220 - 60
])
def test_bluff_ev(fold, equity, bet, pot, expected):
    assert bluff_ev(fold, equity, bet, pot) == pytest.approx(expected)

def test_pure_bluff_is_the_zero_equity_case():
    assert pure_bluff_ev(0.5, 60, 100) == bluff_ev(0.5, 0.0, 60, 100)

def test_equity_when_called_makes_a_bluff_better():
    assert bluff_ev(0.3, 0.3, 60, 100) > bluff_ev(0.3, 0.0, 60, 100)

def test_more_folds_make_a_bluff_better():
    values = [pure_bluff_ev(f / 10, 60, 100) for f in range(11)]
    assert values == sorted(values)

def test_a_bigger_pot_makes_a_bluff_better():
    assert pure_bluff_ev(0.3, 50, 200) > pure_bluff_ev(0.3, 50, 100)

@pytest.mark.parametrize("args", [
    (1.2, 0.0, 60, 100), (-0.1, 0.0, 60, 100), (0.5, 1.5, 60, 100),
    (0.5, -0.1, 60, 100), (0.5, 0.0, 0, 100), (0.5, 0.0, 60, -1),
])
def test_bluff_ev_rejects_bad_input(args):
    with pytest.raises(ValueError):
        bluff_ev(*args)


# ------------------------------------------------ required_fold_probability
@pytest.mark.parametrize("equity, bet, pot, expected", [
    (0.0, 60, 100, 0.375),
    (0.0, 100, 100, 0.5),
    (0.1, 60, 100, 38 / 138),        # if called: 0.1 * 220 - 60 = -38
    (0.35, 60, 100, 0.0),            # profitable even when always called
    (60 / 220, 60, 100, 0.0),        # exactly break-even when called
])
def test_required_fold_probability(equity, bet, pot, expected):
    assert required_fold_probability(equity, bet, pot) == pytest.approx(expected)

def test_for_a_pure_bluff_it_equals_break_even():
    for bet, pot in [(30, 100), (60, 100), (100, 100), (250, 100)]:
        assert required_fold_probability(0.0, bet, pot) == pytest.approx(break_even_fold(bet, pot))

def test_the_required_fold_probability_is_where_ev_is_zero():
    for equity in (0.0, 0.05, 0.1, 0.15):
        for bet, pot in [(30, 100), (60, 100), (100, 150)]:
            required = required_fold_probability(equity, bet, pot)
            if required > 0:
                assert bluff_ev(required, equity, bet, pot) == pytest.approx(0.0, abs=1e-9)

def test_more_equity_means_fewer_folds_needed():
    values = [required_fold_probability(e / 20, 60, 100) for e in range(8)]
    assert values == sorted(values, reverse=True)


# ------------------------------------------------ is_profitable_bluff
def test_profitable_above_break_even():
    assert is_profitable_bluff(0.5, 0.0, 60, 100) is True

def test_not_profitable_at_or_below_break_even():
    assert is_profitable_bluff(0.375, 0.0, 60, 100) is False       # EV is exactly 0
    assert is_profitable_bluff(0.2, 0.0, 60, 100) is False

def test_a_semi_bluff_can_be_profitable_with_few_folds():
    assert is_profitable_bluff(0.2, 0.35, 60, 100) is True

def test_the_margin_demands_a_bigger_profit():
    assert is_profitable_bluff(0.5, 0.0, 60, 100, margin=0.1) is True      # 20 > 10
    assert is_profitable_bluff(0.5, 0.0, 60, 100, margin=0.25) is False    # 20 > 25 is false

def test_profit_flips_exactly_at_the_required_fold_probability():
    required = required_fold_probability(0.1, 60, 100)
    assert is_profitable_bluff(required + 0.01, 0.1, 60, 100) is True
    assert is_profitable_bluff(required - 0.01, 0.1, 60, 100) is False

def test_negative_margin_is_rejected():
    with pytest.raises(ValueError):
        is_profitable_bluff(0.5, 0.0, 60, 100, margin=-1)


# ------------------------------------------------ the information boundary
def test_bluffing_never_touches_the_engine_or_the_players():
    source = pathlib.Path(bluffing.__file__).read_text(encoding="utf-8")
    assert "import engine" not in source and "from engine" not in source
    assert "import player" not in source and "from player" not in source