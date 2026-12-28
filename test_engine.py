import pytest
from player import Player , PlayerStates
from engine import PokerEngine
from action import Action , ActionType
def test_engine():
    p1=Player("CPU1",1000)
    p2=Player("CPU2",1000)
    p3=Player("CPU3",1000)
    p4=Player("CPU4",1000)
    p5=Player("CPU5",1000)
    p6=Player("Manorom",1000)
    Player_list=[p1,p2,p3,p4,p5,p6]
    engine=PokerEngine(Player_list,20,30)
    assert engine.dealer_position == 0
    assert engine.get_blind_positions() == (1,2)
    assert p1.chips == 1000
    assert p2.total_contribution == 0
    engine.post_blinds()
    assert engine.pot == 50
    assert p2.chips == 980

def make_engine(n=3):
    players = [Player(f"P{i}", 1000) for i in range(n)]
    engine = PokerEngine(players, 10, 20)
    engine.start_hand()
    return engine, players

def total(engine, players):
    return sum(p.chips for p in players) + engine.pot

def test_call_raise_fold_conserves_chips():
    engine, players = make_engine()
    p0, p1, p2 = players
    engine.apply_action(p0, Action(ActionType.CALL))
    assert total(engine, players) == 3000
    engine.apply_action(p1, Action(ActionType.RAISE, 20))
    assert total(engine, players) == 3000
    engine.apply_action(p2, Action(ActionType.FOLD))
    assert total(engine, players) == 3000
def test_below_bet():
    engine, players = make_engine()
    p1, p2, p3 = players[0], players[1], players[2]
    engine.start_betting_round()
    with pytest.raises(ValueError):
        engine.apply_action(p2, Action(ActionType.BET, 10))
def test_bet_with_bet():
    engine,players = make_engine()
    p1, p2, p3 = players[0], players[1], players[2]
    with pytest.raises(ValueError):
        engine.apply_action(p1, Action(ActionType.BET, 20))
def test_short_stack_bet_all_in_below_big_blind():
    engine, players = make_engine()
    engine.start_betting_round()
    player = engine.players_to_act[0]
    player.chips = 15
    engine.apply_action(player, Action(ActionType.BET, 15))
    assert player.state == PlayerStates.ALL_IN
    assert engine.last_raise_size == 20

def test_first_to_act_legal():
    engine, players = make_engine()
    first = engine.players_to_act[0]
    assert first is players[0]
    legal = engine.get_legal_actions(first)
    assert set(legal["action_list"]) == {ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN}
def test_BB_LEGAL():
    engine, players = make_engine()
    first = engine.players_to_act[0]
    second = engine.players_to_act[1]
    third= engine.players_to_act[2]
    assert first is players[0]  
    engine.apply_action(first,Action(ActionType.CALL))
    engine.apply_action(second,Action(ActionType.CALL))
    legal = engine.get_legal_actions(third)
    assert set(legal["action_list"]) == {ActionType.CHECK, ActionType.RAISE, ActionType.ALL_IN}
def test_fresh_street():
    engine, players = make_engine()
    p1, p2, p3 = players[0], players[1], players[2]
    engine.start_betting_round()
    legal = engine.get_legal_actions(engine.players_to_act[0])
    assert set(legal["action_list"]) == {ActionType.CHECK, ActionType.BET, ActionType.ALL_IN}

def test_short_stack():
    players = [Player(f"P{i}", 1000) for i in range(3)]
    engine = PokerEngine(players, 20, 30)
    p1, p2, p3 = players[0], players[1], players[2]
    p1.chips = 35
    p2.chips = 1000
    p3.chips = 1000
    engine.start_betting_round()
    engine.start_hand()
    legal = engine.get_legal_actions(engine.players_to_act[0])
    assert set(legal["action_list"]) == {ActionType.CALL, ActionType.FOLD, ActionType.ALL_IN}
    assert legal["max_raise"] == 5
    assert legal["min_raise"] == 30
def test_zero_chips_legal():
    engine, players = make_engine()
    p1, p2, p3 = players[0], players[1], players[2]
    engine.players_to_act[0].chips = 0
    legal = engine.get_legal_actions(engine.players_to_act[0])
    assert set(legal["action_list"]) == set()
def test_out_of_turn_raises():
    engine, players = make_engine()
    with pytest.raises(ValueError):
        engine.apply_action(players[1], Action(ActionType.CALL))

def test_check_when_facing_bet_raises():
    engine, players = make_engine()
    with pytest.raises(ValueError):
        engine.apply_action(players[0], Action(ActionType.CHECK))

def test_award_pot():
    engine, players = make_engine(n=6)
    p1, p2, p3 = players[0], players[1], players[2]
    p4,p5,p6 = players[3],players[4],players[5]
    winners = set()
    with pytest.raises(ValueError):
        engine.award_pot(winners)
    winners1 = (p2, p3, p2)
    with pytest.raises(ValueError):
        engine.award_pot(winners1)
    engine.pot = 100
    winners2 = (p1,p3,p5)
    payouts = engine.award_pot(winners2)
    assert payouts == {'P2': 34, 'P0': 33, 'P4': 33}
    assert engine.pot == 0
    engine.pot = 100
    winners3 = (p3,p1,p5)
    payouts = engine.award_pot(winners2)
    assert payouts == {'P2': 34, 'P0': 33, 'P4': 33}
def test_blinds():
    p1=Player("CPU1",0)
    p2=Player("CPU2",1000)
    p3=Player("CPU3",1000)
    p4=Player("CPU4",1000)
    p5=Player("CPU5",1000)
    p6=Player("Manorom",1000)
    Player_list=[p1,p2,p3,p4,p5,p6]
    engine=PokerEngine(Player_list,20,30)
    p2.state = PlayerStates.OUT
    assert engine.get_blind_positions() == (2,3)
    p3.state = PlayerStates.OUT
    assert engine.get_blind_positions() ==(3,4)
def test_players_in_hand():
    engine,players = make_engine(n=3)
    p1,p2,p3 = players[0],players[1],players[2]
    assert engine.is_hand_over_early() == False
    engine.apply_action( p1 , Action(ActionType.FOLD))
    assert engine.is_hand_over_early() == False
    engine.apply_action( p2 , Action(ActionType.FOLD))
    assert engine.is_hand_over_early() == True
def test_start_hand():
    engine, players = make_engine(n=6)
    players[0].chips = 1000
    players[1].chips = 0
    players[2].chips = 0
    players[3].chips = 0
    players[4].chips = 0
    players[5].chips = 0
    with pytest.raises(ValueError):
        engine.start_hand()
def test_apply_action():
    engine , players = make_engine(n=6)
    with pytest.raises(ValueError):
        engine.apply_action(players[1],Action("FOLD"))
def test_snapshot():
    engine , players = make_engine(n=6)
    engine.start_hand()
    snapshot = engine.build_snapshot(players[0])
    expected_keys = {
        "seat",
        "hand",
        "community_cards",
        "pot_size",
        "to_call",
        "highest_bet",
        "street",
        "legal_actions",
        "players_data",
        "action_history",
    }
    assert expected_keys <= snapshot.keys()
# ---------- hand_number
def test_hand_number_counts_hands():
    players = [Player(f"P{i}", 1000) for i in range(3)]
    engine = PokerEngine(players, 10, 20)
    assert engine.hand_number == 0
    engine.start_hand()
    assert engine.hand_number == 1
    engine.start_hand()
    assert engine.hand_number == 2

def test_hand_number_is_in_the_snapshot():
    engine, players = make_engine()
    assert engine.build_snapshot(players[0])["hand_number"] == 1

def test_a_hand_that_cannot_start_is_not_counted():
    players = [Player("A", 1000), Player("B", 0), Player("C", 0)]
    engine = PokerEngine(players, 10, 20)
    with pytest.raises(ValueError):
        engine.start_hand()
    assert engine.hand_number == 0

def test_hand_number_is_not_changed_by_finishing_a_hand():
    engine, players = make_engine()
    engine.finish_hand()
    assert engine.hand_number == 1


# ---------- the new log fields
def test_call_entry_records_what_was_owed_and_the_pot_before():
    engine, players = make_engine()
    entry = engine.apply_action(players[0], Action(ActionType.CALL))
    assert entry["to_call"] == 20          # P0 faced the big blind
    assert entry["pot"] == 30              # blinds only: 10 + 20
    assert entry["chips_committed"] == 20
    assert entry["bet_to"] == 20

def test_the_small_blind_owes_only_the_difference():
    engine, players = make_engine()
    engine.apply_action(players[0], Action(ActionType.CALL))
    entry = engine.apply_action(players[1], Action(ActionType.CALL))
    assert entry["to_call"] == 10          # 20 minus the 10 already posted
    assert entry["pot"] == 50              # 30 + P0's 20

def test_the_big_blind_option_owes_nothing():
    engine, players = make_engine()
    engine.apply_action(players[0], Action(ActionType.CALL))
    engine.apply_action(players[1], Action(ActionType.CALL))
    entry = engine.apply_action(players[2], Action(ActionType.CHECK))
    assert entry["to_call"] == 0
    assert entry["pot"] == 60

def test_raise_entry_records_the_state_before_the_raise():
    engine, players = make_engine()
    entry = engine.apply_action(players[0], Action(ActionType.RAISE, 20))
    assert entry["to_call"] == 20          # what was owed before raising
    assert entry["pot"] == 30
    assert entry["chips_committed"] == 40  # 20 to call + 20 raise
    assert entry["bet_to"] == 40

def test_fold_entry_records_what_was_owed():
    engine, players = make_engine()
    entry = engine.apply_action(players[0], Action(ActionType.FOLD))
    assert entry["to_call"] == 20
    assert entry["chips_committed"] == 0

def test_log_entries_keep_their_old_keys_and_add_two():
    engine, players = make_engine()
    entry = engine.apply_action(players[0], Action(ActionType.CALL))
    assert set(entry) == {"player", "action", "chips_committed", "bet_to",
                          "street", "to_call", "pot"}

def test_a_street_with_no_bet_owes_nothing():
    engine, players = make_engine()
    engine.start_betting_round()
    first = engine.players_to_act[0]
    entry = engine.apply_action(first, Action(ActionType.CHECK))
    assert entry["to_call"] == 0

def test_snapshot_history_has_the_new_fields_and_is_a_copy():
    engine, players = make_engine()
    engine.apply_action(players[0], Action(ActionType.CALL))
    history = engine.build_snapshot(players[1])["action_history"]
    assert history[0]["to_call"] == 20 and history[0]["pot"] == 30
    history[0]["to_call"] = 999
    history.clear()
    assert engine.action_history[0]["to_call"] == 20
def test_previous_history_starts_empty():
    engine, players = make_engine()
    assert engine.build_snapshot(players[0])["previous_history"] == []

def test_finished_hand_log_moves_to_previous_history():
    engine, players = make_engine()
    engine.apply_action(players[0], Action(ActionType.CALL))
    engine.start_hand()                                   # hand 2 begins
    snapshot = engine.build_snapshot(engine.players_to_act[0])
    assert snapshot["hand_number"] == 2
    assert snapshot["action_history"] == []
    assert len(snapshot["previous_history"]) == 1
    assert snapshot["previous_history"][0]["player"] == "P0"

def test_a_hand_that_cannot_start_keeps_the_log_and_the_previous_log():
    engine, players = make_engine()
    engine.apply_action(players[0], Action(ActionType.CALL))
    players[1].chips = 0
    players[2].chips = 0
    with pytest.raises(ValueError):
        engine.start_hand()
    assert len(engine.action_history) == 1
    assert engine.previous_history == []
    assert engine.hand_number == 1