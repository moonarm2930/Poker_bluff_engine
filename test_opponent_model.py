import pathlib
import pytest

import opponent_model
from action import ActionType as T
from opponent_model import (OpponentStats, OpponentTracker, is_aggressive, smoothed,
                            PRIOR_STRENGTH, PRIORS)


def entry(name, kind, street="preflop", to_call=0, committed=0):
    return {"player": name, "action": kind, "chips_committed": committed,
            "bet_to": committed, "street": street, "to_call": to_call, "pot": 30}

def snap(hand, history, previous=()):
    return {"hand_number": hand, "action_history": list(history),
            "previous_history": list(previous)}

def tracker_after(*entries, hand=1):
    t = OpponentTracker("Me")
    t.observe(snap(hand, entries))
    return t


# ---------------------------------------------------------------- smoothed
def test_no_data_gives_the_prior():
    assert smoothed(0, 0, 0.4) == pytest.approx(0.4)

@pytest.mark.parametrize("events, opportunities, expected", [
    (0, 1, 2 / 6),
    (1, 1, 3 / 6),
    (10, 10, 12 / 15),
    (0, 10, 2 / 15),
    (50, 100, 52 / 105),
])
def test_smoothed_values(events, opportunities, expected):
    assert smoothed(events, opportunities, 0.4) == pytest.approx(expected)

def test_smoothing_fades_with_data():
    assert smoothed(900, 1000, 0.4) == pytest.approx(902 / 1005)
    assert smoothed(900, 1000, 0.4) > 0.89

def test_smoothed_stays_between_zero_and_one():
    for opportunities in (0, 1, 7, 50):
        for events in range(opportunities + 1):
            assert 0.0 <= smoothed(events, opportunities, 0.4) <= 1.0

@pytest.mark.parametrize("args", [(-1, 5, 0.4), (6, 5, 0.4), (1, -2, 0.4), (1, 5, 1.5), (1, 5, -0.1)])
def test_smoothed_rejects_nonsense(args):
    with pytest.raises(ValueError):
        smoothed(*args)

def test_smoothed_rejects_zero_strength():
    with pytest.raises(ValueError):
        smoothed(1, 5, 0.4, strength=0)


# ---------------------------------------------------------------- is_aggressive
@pytest.mark.parametrize("kind, to_call, committed, expected", [
    (T.BET, 0, 40, True),
    (T.RAISE, 20, 60, True),
    (T.CALL, 20, 20, False),
    (T.CHECK, 0, 0, False),
    (T.FOLD, 20, 0, False),
    (T.ALL_IN, 0, 100, True),        # all-in with nothing to call: a bet
    (T.ALL_IN, 20, 300, True),       # all-in over a bet: a raise
    (T.ALL_IN, 30, 30, False),       # all-in that only calls
    (T.ALL_IN, 30, 12, False),       # short all-in call
])
def test_is_aggressive(kind, to_call, committed, expected):
    assert is_aggressive(entry("A", kind, to_call=to_call, committed=committed)) is expected


# ---------------------------------------------------------------- pre-flop counting
def test_preflop_fold_check_call_and_raise():
    t = tracker_after(
        entry("Fold", T.FOLD, to_call=20),
        entry("Check", T.CHECK),
        entry("Call", T.CALL, to_call=20, committed=20),
        entry("Raise", T.RAISE, to_call=20, committed=60),
    )
    assert (t.stats["Fold"].preflop_hands, t.stats["Fold"].entered) == (1, 0)
    assert (t.stats["Check"].preflop_hands, t.stats["Check"].entered) == (1, 0)
    assert (t.stats["Call"].entered, t.stats["Call"].preflop_raises) == (1, 0)
    assert (t.stats["Raise"].entered, t.stats["Raise"].preflop_raises) == (1, 1)

def test_preflop_all_in_as_a_raise_and_as_a_call():
    t = tracker_after(
        entry("Shove", T.ALL_IN, to_call=20, committed=1000),
        entry("ShortCall", T.ALL_IN, to_call=20, committed=15),
    )
    assert (t.stats["Shove"].entered, t.stats["Shove"].preflop_raises) == (1, 1)
    assert (t.stats["ShortCall"].entered, t.stats["ShortCall"].preflop_raises) == (1, 0)

def test_only_the_first_preflop_action_of_a_hand_counts():
    t = tracker_after(
        entry("A", T.CALL, to_call=20, committed=20),
        entry("B", T.RAISE, to_call=20, committed=60),
        entry("A", T.RAISE, to_call=40, committed=100),       # A re-raises later
    )
    assert t.stats["A"].preflop_hands == 1
    assert t.stats["A"].preflop_raises == 0

def test_my_own_actions_are_never_counted():
    t = tracker_after(entry("Me", T.RAISE, to_call=20, committed=60), entry("A", T.FOLD, to_call=20))
    assert "Me" not in t.stats
    assert "A" in t.stats


# ---------------------------------------------------------------- post-flop counting
def test_folding_and_calling_a_bet_after_the_flop():
    t = tracker_after(
        entry("A", T.FOLD, street="flop", to_call=30),
        entry("B", T.CALL, street="flop", to_call=30, committed=30),
    )
    assert (t.stats["A"].faced_bet, t.stats["A"].folded_to_bet) == (1, 1)
    assert (t.stats["B"].faced_bet, t.stats["B"].folded_to_bet) == (1, 0)

def test_acting_with_nothing_to_pay_is_not_facing_a_bet():
    t = tracker_after(entry("A", T.CHECK, street="turn", to_call=0))
    assert t.stats["A"].faced_bet == 0
    assert t.stats["A"].post_actions == 1

def test_preflop_folds_do_not_count_as_folding_to_a_bet():
    t = tracker_after(entry("A", T.FOLD, street="preflop", to_call=20))
    assert t.stats["A"].faced_bet == 0

def test_postflop_aggression_is_counted():
    t = tracker_after(
        entry("A", T.BET, street="flop", committed=40),
        entry("A", T.RAISE, street="turn", to_call=40, committed=120),
        entry("A", T.CHECK, street="river"),
        entry("A", T.ALL_IN, street="river", to_call=50, committed=50),    # a call
    )
    assert t.stats["A"].post_actions == 4
    assert t.stats["A"].post_aggressive == 2


# ---------------------------------------------------------------- not counting twice
def test_observing_the_same_snapshot_twice_counts_once():
    t = OpponentTracker("Me")
    s = snap(1, [entry("A", T.CALL, to_call=20, committed=20)])
    t.observe(s)
    t.observe(s)
    assert t.stats["A"].preflop_hands == 1

def test_only_new_entries_are_counted_as_the_log_grows():
    t = OpponentTracker("Me")
    log = [entry("A", T.CALL, to_call=20, committed=20)]
    t.observe(snap(1, log))
    log.append(entry("B", T.FOLD, street="flop", to_call=30))
    t.observe(snap(1, log))
    t.observe(snap(1, log))
    assert t.stats["A"].preflop_hands == 1
    assert t.stats["B"].folded_to_bet == 1


# ---------------------------------------------------------------- across hands
def test_the_tail_of_the_previous_hand_is_counted_once():
    first = entry("A", T.RAISE, to_call=20, committed=60)
    tail = entry("B", T.FOLD, street="flop", to_call=30)
    t = OpponentTracker("Me")
    t.observe(snap(1, [first]))                              # we saw only the first entry
    t.observe(snap(2, [], previous=[first, tail]))           # next hand: the whole log
    assert t.stats["B"].folded_to_bet == 1                   # the part we missed
    assert t.stats["A"].preflop_hands == 1                   # not counted twice
    assert t.stats["A"].preflop_raises == 1

def test_the_same_player_is_counted_again_in_a_new_hand():
    t = OpponentTracker("Me")
    t.observe(snap(1, [entry("A", T.CALL, to_call=20, committed=20)]))
    t.observe(snap(2, [entry("A", T.FOLD, to_call=20)],
                   previous=[entry("A", T.CALL, to_call=20, committed=20)]))
    assert t.stats["A"].preflop_hands == 2
    assert t.stats["A"].entered == 1

def test_a_bot_that_missed_one_hand_still_gets_the_previous_log():
    t = OpponentTracker("Me")
    t.observe(snap(5, [], previous=[entry("A", T.FOLD, to_call=20)]))   # first look is at hand 5
    assert t.stats["A"].preflop_hands == 1

def test_hands_missed_entirely_are_lost_but_the_latest_is_recovered():
    t = OpponentTracker("Me")
    t.observe(snap(1, [entry("A", T.CALL, to_call=20, committed=20)]))
    t.observe(snap(4, [], previous=[entry("B", T.FOLD, to_call=20)]))   # hands 2 and 3 unseen
    assert t.stats["A"].preflop_hands == 1
    assert t.stats["B"].preflop_hands == 1

def test_the_first_hand_ignores_previous_history():
    t = OpponentTracker("Me")
    t.observe(snap(1, [], previous=[entry("Ghost", T.FOLD, to_call=20)]))
    assert "Ghost" not in t.stats

def test_a_new_game_with_the_hand_counter_reset_still_works():
    t = OpponentTracker("Me")
    t.observe(snap(7, [entry("A", T.CALL, to_call=20, committed=20)]))
    t.observe(snap(1, [entry("B", T.CALL, to_call=20, committed=20)]))
    assert t.stats["B"].preflop_hands == 1


# ---------------------------------------------------------------- the rates
def test_an_unseen_player_has_the_priors():
    t = OpponentTracker("Me")
    assert t.fold_to_bet_rate("Nobody") == pytest.approx(PRIORS["fold_to_bet"])
    s = t.stats_for("Nobody")
    assert s.enter_rate() == pytest.approx(PRIORS["enter"])
    assert s.preflop_raise_rate() == pytest.approx(PRIORS["preflop_raise"])
    assert s.aggression() == pytest.approx(PRIORS["aggression"])
    assert "Nobody" not in t.stats                           # asking does not create a record

def test_one_fold_moves_the_estimate_a_little():
    t = tracker_after(entry("A", T.FOLD, street="flop", to_call=30))
    assert t.fold_to_bet_rate("A") == pytest.approx(3 / 6)

def test_a_player_who_always_enters_looks_loose():
    s = OpponentStats()
    for _ in range(10):
        s.record_preflop(entry("A", T.CALL, to_call=20, committed=20))
    assert s.enter_rate() == pytest.approx((10 + 5 * 0.35) / 15)

def test_a_player_who_always_folds_to_bets_looks_foldy():
    s = OpponentStats()
    for _ in range(20):
        s.record_postflop(entry("A", T.FOLD, street="flop", to_call=30))
    assert s.fold_to_bet_rate() > 0.85

def test_rates_approach_the_real_frequency():
    s = OpponentStats()
    for i in range(100):
        kind = T.FOLD if i % 2 == 0 else T.CALL
        s.record_postflop(entry("A", kind, street="flop", to_call=30, committed=0 if i % 2 == 0 else 30))
    assert s.fold_to_bet_rate() == pytest.approx(0.5, abs=0.02)

def test_opponents_are_tracked_separately():
    t = tracker_after(entry("Fish", T.CALL, street="flop", to_call=30, committed=30),
                      entry("Nit", T.FOLD, street="flop", to_call=30))
    assert t.fold_to_bet_rate("Nit") > t.fold_to_bet_rate("Fish")

def test_two_bots_can_read_the_same_opponent_differently():
    saw_a_lot = OpponentTracker("X")
    saw_a_little = OpponentTracker("Y")
    folds = [entry("A", T.FOLD, street="flop", to_call=30) for _ in range(10)]
    calls = [entry("A", T.CALL, street="flop", to_call=30, committed=30) for _ in range(9)]
    saw_a_lot.observe(snap(1, folds))
    saw_a_little.observe(snap(1, folds[:1] + calls))
    assert saw_a_lot.fold_to_bet_rate("A") == pytest.approx(12 / 15)
    assert saw_a_little.fold_to_bet_rate("A") == pytest.approx(3 / 15)


# ---------------------------------------------------------------- style and description
def test_style_is_unknown_with_little_data():
    s = OpponentStats()
    for _ in range(7):
        s.record_preflop(entry("A", T.CALL, to_call=20, committed=20))
    assert s.style() == "unknown"

def test_loose_aggressive_style():
    s = OpponentStats()
    for _ in range(10):
        s.record_preflop(entry("A", T.RAISE, to_call=20, committed=60))
        s.record_postflop(entry("A", T.BET, street="flop", committed=40))
    assert s.style() == "loose-aggressive"

def test_tight_passive_style():
    s = OpponentStats()
    for _ in range(10):
        s.record_preflop(entry("A", T.FOLD, to_call=20))
        s.record_postflop(entry("A", T.CHECK, street="flop"))
    assert s.style() == "tight-passive"

def test_describe_for_an_unseen_player():
    text = OpponentTracker("Me").describe("Zed")
    assert text.startswith("Opponent: Zed")
    assert "Pre-flop participation: 35%" in text
    assert "Raise frequency: 12%" in text
    assert "Fold-to-bet estimate: 40%" in text
    assert "0 pre-flop hands, 0 bets faced" in text

def test_describe_after_some_observations():
    t = tracker_after(entry("A", T.FOLD, street="flop", to_call=30))
    assert "Fold-to-bet estimate: 50%" in t.describe("A")
    assert "1 bets faced" in t.describe("A")


# ---------------------------------------------------------------- the information boundary
def test_the_tracker_never_touches_the_engine():
    source = pathlib.Path(opponent_model.__file__).read_text(encoding="utf-8")
    assert "import engine" not in source
    assert "from engine" not in source

def test_the_tracker_works_from_a_hand_built_snapshot():
    t = OpponentTracker("Me")
    t.observe({"hand_number": 1, "previous_history": [],
               "action_history": [entry("A", T.CALL, to_call=20, committed=20)]})
    assert t.stats["A"].entered == 1

def test_the_tracker_does_not_modify_the_snapshot():
    import copy
    s = snap(2, [entry("A", T.FOLD, to_call=20)], previous=[entry("B", T.FOLD, to_call=20)])
    before = copy.deepcopy(s)
    OpponentTracker("Me").observe(s)
    assert s == before