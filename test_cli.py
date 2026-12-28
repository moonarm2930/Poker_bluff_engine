from evaluator import best_hand
import types
import pytest
from action import ActionType
from bots import CallBot
from cli import (format_cards, format_action, format_table, format_options,format_result, format_showdown, print_event, make_printer,format_explanation)
from engine import PokerEngine
from game import play_hand
from helper import hand
from player import Player, PlayerStates


class FoldBot(Player):
    def get_action(self, snapshot):
        from action import Action
        return Action(ActionType.FOLD)


def make_engine(n=3, bot_class=Player, sb=10, bb=20):
    players = [bot_class(f"P{i}", 1000) for i in range(n)]
    engine = PokerEngine(players, sb, bb)
    engine.start_hand()
    return engine, players


# ------------------------------------------------ format_cards
def test_no_cards_is_a_dash():
    assert format_cards([]) == "--"

def test_one_card():
    assert format_cards(hand("AS")) == "A♠"

def test_several_cards():
    assert format_cards(hand("AS 10H KD 2C")) == "A♠ 10♥ K♦ 2♣"

def test_five_cards():
    assert format_cards(hand("2C 7H 9D JS KH")) == "2♣ 7♥ 9♦ J♠ K♥"


# ------------------------------------------------ format_action
def entry(kind, committed=0, bet_to=0, name="P"):
    return {"player": name, "action": kind, "chips_committed": committed,
            "bet_to": bet_to, "street": "flop"}

@pytest.mark.parametrize("kind, committed, bet_to, expected", [
    (ActionType.FOLD, 0, 0, "P folds"),
    (ActionType.CHECK, 0, 0, "P checks"),
    (ActionType.CALL, 30, 30, "P calls (30)"),
    (ActionType.CALL, 0, 30, "P checks"),            # a "call" that cost nothing
    (ActionType.BET, 40, 40, "P bets 40"),
    (ActionType.RAISE, 60, 90, "P raises to 90"),
    (ActionType.ALL_IN, 1000, 1000, "P is all-in for 1000"),
])
def test_format_action(kind, committed, bet_to, expected):
    assert format_action(entry(kind, committed, bet_to)) == expected

def test_format_action_uses_the_player_name():
    assert format_action(entry(ActionType.FOLD, name="Wildcard")) == "Wildcard folds"

def test_format_action_unknown_action_raises():
    bad = entry(types.SimpleNamespace(name="WHAT"))
    with pytest.raises(ValueError):
        format_action(bad)


# ------------------------------------------------ format_options (hand-built snapshots)
def options_snapshot(allowed, highest=30, to_call=30):
    return {"highest_bet": highest,
            "legal_actions": {"action_list": allowed, "to_call": to_call,
                              "min_raise": 30, "max_raise": 970,
                              "min_bet": 30, "max_bet": 1000}}

def test_options_facing_a_bet():
    snap = options_snapshot([ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN])
    assert format_options(snap) == "(f)old  (c)all 30  (r)aise to 60-1000  (a)ll-in"

def test_options_big_blind_option():
    snap = options_snapshot([ActionType.CHECK, ActionType.RAISE, ActionType.ALL_IN], to_call=0)
    assert format_options(snap) == "chec(k)  (r)aise to 60-1000  (a)ll-in"

def test_options_fresh_street():
    snap = options_snapshot([ActionType.CHECK, ActionType.BET, ActionType.ALL_IN], highest=0, to_call=0)
    assert format_options(snap) == "chec(k)  (b)et 30-1000  (a)ll-in"

def test_options_short_stack_has_no_raise():
    snap = options_snapshot([ActionType.FOLD, ActionType.CALL, ActionType.ALL_IN])
    text = format_options(snap)
    assert "(r)aise" not in text and "(c)all 30" in text

def test_options_with_nothing_allowed_is_empty():
    assert format_options(options_snapshot([])) == ""

def test_options_from_a_real_engine():
    engine, players = make_engine()                       # P0 acts first, facing 20
    text = format_options(engine.build_snapshot(players[0]))
    assert text == "(f)old  (c)all 20  (r)aise to 40-1000  (a)ll-in"


# ------------------------------------------------ format_table (real engine)
def table_lines(engine, player):
    return format_table(engine.build_snapshot(player)).split("\n")

def row(lines, name):
    return next(l for l in lines if name in l)

def test_table_header():
    engine, players = make_engine()
    lines = table_lines(engine, players[0])
    assert lines[0] == "=== PREFLOP ==="
    assert lines[1] == "Board : --"
    assert lines[2] == "Pot   : 30"                       # blinds 10 + 20
    assert lines[3] == f"Your hand: {format_cards(players[0].hand)}"

def test_table_shows_every_player_in_seat_order():
    engine, players = make_engine(n=6)
    text = format_table(engine.build_snapshot(players[0]))
    positions = [text.index(f"P{i}") for i in range(6)]
    assert positions == sorted(positions)

def test_table_markers_for_dealer_and_blinds():
    engine, players = make_engine()                       # dealer 0, SB 1, BB 2
    lines = table_lines(engine, players[0])
    assert "P0 (D)" in row(lines, "P0")
    assert "P1 (SB)" in row(lines, "P1")
    assert "P2 (BB)" in row(lines, "P2")

def test_table_marks_only_your_own_seat():
    engine, players = make_engine()
    for hero in players:
        lines = table_lines(engine, hero)
        starred = [l for l in lines if l.startswith("* ")]
        assert len(starred) == 1
        assert hero.name in starred[0]

def test_table_shows_stacks_and_bets():
    engine, players = make_engine()
    lines = table_lines(engine, players[0])
    assert "980" in row(lines, "P2")                      # big blind: 1000 - 20
    assert "990" in row(lines, "P1")                      # small blind: 1000 - 10
    assert "1000" in row(lines, "P0")

def test_table_shows_folded_and_all_in_players():
    engine, players = make_engine()
    players[1].state = PlayerStates.OUT
    players[2].state = PlayerStates.ALL_IN
    lines = table_lines(engine, players[0])
    assert row(lines, "P1").rstrip().endswith("out")
    assert row(lines, "P2").rstrip().endswith("all-in")
    assert not row(lines, "P0").rstrip().endswith(("out", "all-in"))

def test_table_shows_the_board_on_later_streets():
    engine, players = make_engine()
    engine.street = "flop"
    engine.deal_community(3)
    lines = table_lines(engine, players[0])
    assert lines[0] == "=== FLOP ==="
    assert lines[1] == f"Board : {format_cards(engine.community_cards)}"

def test_table_never_shows_other_players_cards():
    engine, players = make_engine(n=6)
    screen = format_table(engine.build_snapshot(players[0]))
    for card in players[0].hand:
        assert str(card) in screen
    for other in players[1:]:
        for card in other.hand:
            assert str(card) not in screen


# ------------------------------------------------ format_result
def test_result_for_a_fold_out():
    data = {"payouts": {"A": 50}, "showdown": False}
    assert format_result(data) == "A wins 50 (everyone folded)"

def test_result_for_a_showdown():
    data = {"payouts": {"A": 30, "B": 20}, "showdown": True}
    assert format_result(data) == "A wins 30, B wins 20 at showdown"


# ------------------------------------------------ format_showdown
def showdown_data(winners):
    return {"winners": winners,
            "hands": {"Me": hand("10S 10D"), "Wildcard": hand("AS KD")},
            "hand_names": {"Me": "Pair of Tens", "Wildcard": "Ace-high"}}

def test_showdown_lists_every_hand():
    text = format_showdown(showdown_data(["Me"]))
    lines = text.split("\n")
    assert lines[0] == "--- Showdown ---"
    assert len(lines) == 3
    assert "10♠ 10♦" in text and "A♠ K♦" in text
    assert "Pair of Tens" in text and "Ace-high" in text

def test_showdown_marks_one_winner():
    lines = format_showdown(showdown_data(["Me"])).split("\n")
    assert row(lines, "Me").endswith("<- wins")
    assert "<- wins" not in row(lines, "Wildcard")

def test_showdown_marks_a_tie():
    text = format_showdown(showdown_data(["Me", "Wildcard"]))
    assert text.count("<- wins") == 2

def test_showdown_columns_line_up():
    lines = format_showdown(showdown_data(["Me"])).split("\n")
    assert row(lines, "Me").index("Pair of Tens") == row(lines, "Wildcard").index("Ace-high")


# ------------------------------------------------ print_event
def test_event_hand_start(capsys):
    print_event("hand_start", {"dealer": "A", "small_blind": "B", "big_blind": "C"})
    assert "New hand. Dealer: A, SB: B, BB: C" in capsys.readouterr().out

def test_event_action(capsys):
    print_event("action", entry(ActionType.RAISE, 60, 90))
    assert "P raises to 90" in capsys.readouterr().out

def test_event_street(capsys):
    print_event("street", {"street": "flop", "cards": hand("2C 7H 9D")})
    assert "--- FLOP: 2♣ 7♥ 9♦ ---" in capsys.readouterr().out

def test_event_hand_over_at_showdown_prints_hands_then_result(capsys):
    data = showdown_data(["Me"])
    data.update({"payouts": {"Me": 100}, "showdown": True})
    print_event("hand_over", data)
    out = capsys.readouterr().out
    assert "--- Showdown ---" in out
    assert "Pair of Tens" in out
    assert "Me wins 100 at showdown" in out
    assert out.index("--- Showdown ---") < out.index("Me wins 100")

def test_event_hand_over_after_a_fold_out_reveals_nothing(capsys):
    print_event("hand_over", {"winners": ["Me"], "payouts": {"Me": 50}, "showdown": False})
    out = capsys.readouterr().out
    assert "Me wins 50 (everyone folded)" in out
    assert "Showdown" not in out

def test_unknown_event_prints_nothing(capsys):
    print_event("something_else", {})
    assert capsys.readouterr().out == ""


# ------------------------------------------------ make_printer
def test_printer_shows_only_the_heros_cards_at_hand_start(capsys):
    engine, players = make_engine(n=6)
    make_printer(players[0])("hand_start", {"dealer": "P0", "small_blind": "P1", "big_blind": "P2"})
    out = capsys.readouterr().out
    assert f"Your cards: {format_cards(players[0].hand)}" in out
    assert "New hand. Dealer: P0" in out
    for other in players[1:]:
        for card in other.hand:
            assert str(card) not in out

def test_printer_does_not_repeat_the_cards_on_other_events(capsys):
    hero = Player("Hero", 1000)
    hero.hand = hand("AS KD")
    printer = make_printer(hero)
    printer("action", entry(ActionType.FOLD))
    printer("street", {"street": "flop", "cards": hand("2C 7H 9D")})
    printer("hand_over", {"winners": ["X"], "payouts": {"X": 10}, "showdown": False})
    assert "Your cards" not in capsys.readouterr().out


# ------------------------------------------------ a whole hand on screen
def test_full_hand_with_a_showdown(capsys):
    engine, players = make_engine(n=3, bot_class=CallBot, sb=20, bb=30)
    play_hand(engine, on_event=make_printer(players[0]))
    out = capsys.readouterr().out
    assert out.count("Your cards:") == 1
    assert "New hand. Dealer: P0" in out
    assert "--- FLOP:" in out and "--- TURN:" in out and "--- RIVER:" in out
    assert out.index("--- FLOP:") < out.index("--- TURN:") < out.index("--- RIVER:")
    assert "--- Showdown ---" in out
    block = out.split("--- Showdown ---")[1]
    for player in players:                                # CallBots never fold
        assert player.name in block
    assert "<- wins" in block

def test_full_hand_that_ends_in_a_fold_out(capsys):
    engine, players = make_engine(n=3, bot_class=FoldBot, sb=20, bb=30)
    play_hand(engine, on_event=make_printer(players[0]))
    out = capsys.readouterr().out
    assert "(everyone folded)" in out
    assert "Showdown" not in out
    assert "--- FLOP:" not in out
def bot_like(reason="pure bluff", equity=0.123, name="Nitpick"):
    return types.SimpleNamespace(name=name, last_reason=reason, last_equity=equity)

def test_explanation_line():
    assert format_explanation(bot_like()) == "      [Nitpick: pure bluff; thinks it wins 12%]"

def test_explanation_without_an_equity():
    assert format_explanation(bot_like(equity=None)) == "      [Nitpick: pure bluff]"

def test_explanation_for_a_bot_without_reasons():
    assert format_explanation(types.SimpleNamespace(name="Caller")) == "      [Caller: no reason recorded]"

def test_printer_explains_the_bots_after_their_action(capsys):
    hero = Player("Hero", 1000)
    printer = make_printer(hero, {"Nitpick": bot_like()})
    printer("action", entry(ActionType.BET, 50, 50, name="Nitpick"))
    lines = capsys.readouterr().out.rstrip("\n").split("\n")
    assert lines == ["Nitpick bets 50", "      [Nitpick: pure bluff; thinks it wins 12%]"]

def test_printer_does_not_explain_other_players(capsys):
    printer = make_printer(Player("Hero", 1000), {"Nitpick": bot_like()})
    printer("action", entry(ActionType.CALL, 30, 30, name="Hero"))
    assert "[" not in capsys.readouterr().out

def test_printer_without_a_map_prints_no_explanations(capsys):
    printer = make_printer(Player("Hero", 1000))
    printer("action", entry(ActionType.BET, 50, 50, name="Nitpick"))
    assert capsys.readouterr().out == "Nitpick bets 50\n"