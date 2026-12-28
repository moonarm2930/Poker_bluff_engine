import pytest
from action import Action, ActionType
from bots import CallBot
from cli import format_cards
from engine import PokerEngine
from human import HumanPlayer, QuitGame, COMMANDS
from player import Player, PlayerStates


def feed(monkeypatch, answers):
    """input() returns the given answers in order. Returns the iterator, so a
    test can check that every answer was used (nothing left over)."""
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _="": next(it))
    return it

def make_human_engine():
    """3 players, blinds 20/30. The human is seat 0 and acts first, facing 30.
    Raise-to range is 60 to 1000."""
    human = HumanPlayer("Hero", 1000)
    players = [human, CallBot("Bot1", 1000), CallBot("Bot2", 1000)]
    engine = PokerEngine(players, 20, 30)
    engine.start_hand()
    return engine, human

def make_fresh_street_engine():
    """The human acts first on a street with no bet yet: CHECK, BET or ALL_IN.
    The human posted the small blind, so has 980 chips: bet range is 30 to 980."""
    human = HumanPlayer("Hero", 1000)
    players = [CallBot("Bot1", 1000), human, CallBot("Bot2", 1000)]
    engine = PokerEngine(players, 20, 30)
    engine.start_hand()
    engine.start_betting_round()
    assert engine.players_to_act[0] is human
    return engine, human

def ask(monkeypatch, engine, human, answers):
    """Run get_action with scripted answers. Returns (action, leftover answers)."""
    it = feed(monkeypatch, answers)
    action = human.get_action(engine.build_snapshot(human))
    return action, list(it)


# ------------------------------------------------ basics
def test_construction():
    human = HumanPlayer("Hero", 1000)
    assert isinstance(human, Player)
    assert human.name == "Hero" and human.chips == 1000

def test_command_letters():
    assert COMMANDS == {"f": ActionType.FOLD, "k": ActionType.CHECK, "c": ActionType.CALL,
                        "b": ActionType.BET, "r": ActionType.RAISE, "a": ActionType.ALL_IN}

@pytest.mark.parametrize("answers, expected", [
    (["c"], ActionType.CALL),
    (["f"], ActionType.FOLD),
    (["C"], ActionType.CALL),            # upper case is accepted
    (["  c  "], ActionType.CALL),        # so are spaces
    (["F"], ActionType.FOLD),
])
def test_simple_commands(monkeypatch, answers, expected):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, answers)
    assert action.action_type is expected
    assert action.amount is None
    assert left == []


# ------------------------------------------------ rejected input, then a valid command
def test_garbage_and_blank_are_re_asked(monkeypatch, capsys):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["zzz", "", "c"])
    assert action.action_type is ActionType.CALL
    assert left == []
    assert capsys.readouterr().out.count("Unknown Command.") == 2

def test_check_is_rejected_when_facing_a_bet(monkeypatch, capsys):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["k", "c"])
    assert action.action_type is ActionType.CALL
    assert left == []
    assert "CHECK is not allowed right now." in capsys.readouterr().out

def test_bet_is_rejected_when_a_bet_exists(monkeypatch, capsys):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["b", "c"])
    assert action.action_type is ActionType.CALL
    assert "BET is not allowed right now." in capsys.readouterr().out


# ------------------------------------------------ raising (raise TO, converted to raise BY)
def test_raise_to_90_is_a_raise_by_60(monkeypatch):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["r", "90"])
    assert action.action_type is ActionType.RAISE
    assert action.amount == 60                         # 90 minus the current bet of 30
    assert left == []

@pytest.mark.parametrize("target, expected_by", [(60, 30), (1000, 970)])
def test_raise_limits_are_accepted(monkeypatch, target, expected_by):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["r", str(target)])
    assert action.amount == expected_by

def test_raise_outside_the_range_is_re_asked(monkeypatch, capsys):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["r", "59", "1001", "90"])
    assert action.amount == 60
    assert left == []
    assert capsys.readouterr().out.count("Amount must be between 60 and 1000.") == 2

@pytest.mark.parametrize("bad", ["abc", "9.5", "-"])
def test_non_numbers_are_re_asked(monkeypatch, capsys, bad):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["r", bad, "90"])
    assert action.amount == 60
    assert left == []
    assert "Please enter a whole number." in capsys.readouterr().out

def test_spaces_around_a_number_are_ignored(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["r", "  90  "])
    assert action.amount == 60

@pytest.mark.parametrize("cancel", ["x", "X", ""])
def test_cancelling_an_amount_returns_to_the_main_prompt(monkeypatch, cancel):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["r", cancel, "c"])
    assert action.action_type is ActionType.CALL
    assert left == []


# ------------------------------------------------ all-in confirmation
def test_all_in_confirmed(monkeypatch):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["a", "y"])
    assert action.action_type is ActionType.ALL_IN
    assert left == []

def test_all_in_confirmation_ignores_case(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["a", "Y"])
    assert action.action_type is ActionType.ALL_IN

@pytest.mark.parametrize("answer", ["n", "", "maybe"])
def test_all_in_declined_returns_to_the_main_prompt(monkeypatch, answer):
    engine, human = make_human_engine()
    action, left = ask(monkeypatch, engine, human, ["a", answer, "c"])
    assert action.action_type is ActionType.CALL
    assert left == []


# ------------------------------------------------ a street with no bet: CHECK / BET
def test_check_on_a_fresh_street(monkeypatch):
    engine, human = make_fresh_street_engine()
    action, _ = ask(monkeypatch, engine, human, ["k"])
    assert action.action_type is ActionType.CHECK

@pytest.mark.parametrize("amount", [30, 500, 980])
def test_bet_within_the_range(monkeypatch, amount):
    engine, human = make_fresh_street_engine()
    action, left = ask(monkeypatch, engine, human, ["b", str(amount)])
    assert action.action_type is ActionType.BET
    assert action.amount == amount
    assert left == []

def test_bet_outside_the_range_is_re_asked(monkeypatch, capsys):
    engine, human = make_fresh_street_engine()
    action, left = ask(monkeypatch, engine, human, ["b", "29", "981", "100"])
    assert action.amount == 100
    assert left == []
    assert capsys.readouterr().out.count("Amount must be between 30 and 980.") == 2

def test_cancelling_a_bet(monkeypatch):
    engine, human = make_fresh_street_engine()
    action, _ = ask(monkeypatch, engine, human, ["b", "x", "k"])
    assert action.action_type is ActionType.CHECK

@pytest.mark.parametrize("wrong, name", [("c", "CALL"), ("f", "FOLD"), ("r", "RAISE")])
def test_actions_that_make_no_sense_without_a_bet(monkeypatch, capsys, wrong, name):
    engine, human = make_fresh_street_engine()
    action, _ = ask(monkeypatch, engine, human, [wrong, "k"])
    assert action.action_type is ActionType.CHECK
    assert f"{name} is not allowed right now." in capsys.readouterr().out


# ------------------------------------------------ quitting and errors
@pytest.mark.parametrize("answer", ["q", "Q", " q "])
def test_quit(monkeypatch, answer):
    engine, human = make_human_engine()
    feed(monkeypatch, [answer])
    with pytest.raises(QuitGame):
        human.get_action(engine.build_snapshot(human))

def test_no_legal_actions_is_an_error():
    human = HumanPlayer("Hero", 1000)
    with pytest.raises(ValueError):
        human.get_action({"legal_actions": {"action_list": []}})


# ------------------------------------------------ the screen
def test_screen_shows_the_situation_and_only_your_cards(monkeypatch, capsys):
    engine, human = make_human_engine()
    feed(monkeypatch, ["c"])
    human.get_action(engine.build_snapshot(human))
    screen = capsys.readouterr().out
    assert "PREFLOP" in screen and "Pot" in screen
    assert f"Your hand: {format_cards(human.hand)}" in screen
    assert "(f)old" in screen and "(c)all 30" in screen
    assert "(k) check" not in screen and "(b)et" not in screen
    for bot in engine.players[1:]:
        for card in bot.hand:
            assert str(card) not in screen


# ------------------------------------------------ the engine accepts what the human returns
def test_engine_accepts_a_raise(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["r", "90"])
    engine.apply_action(human, action)
    assert human.current_bet == 90
    assert engine.pot == 50 + 90                       # blinds 20 + 30, plus 90
    assert human not in engine.players_to_act
    assert len(engine.players_to_act) == 2             # the bots must respond
    assert engine.pot + sum(p.chips for p in engine.players) == 3000

def test_engine_accepts_a_call(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["c"])
    engine.apply_action(human, action)
    assert human.current_bet == 30
    assert engine.pot == 80

def test_engine_accepts_a_fold(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["f"])
    engine.apply_action(human, action)
    assert human.state == PlayerStates.OUT

def test_engine_accepts_all_in(monkeypatch):
    engine, human = make_human_engine()
    action, _ = ask(monkeypatch, engine, human, ["a", "y"])
    engine.apply_action(human, action)
    assert human.chips == 0
    assert human.state == PlayerStates.ALL_IN

def test_engine_accepts_a_bet_and_a_check(monkeypatch):
    engine, human = make_fresh_street_engine()
    action, _ = ask(monkeypatch, engine, human, ["b", "100"])
    engine.apply_action(human, action)
    assert human.current_bet == 100


# ------------------------------------------------ _ask_amount on its own
def test_ask_amount_boundaries(monkeypatch):
    human = HumanPlayer("Hero", 1000)
    feed(monkeypatch, ["10"])
    assert human._ask_amount("X", 10, 20) == 10
    feed(monkeypatch, ["20"])
    assert human._ask_amount("X", 10, 20) == 20

def test_ask_amount_re_asks_then_cancels(monkeypatch, capsys):
    human = HumanPlayer("Hero", 1000)
    feed(monkeypatch, ["9", "21", "x"])
    assert human._ask_amount("X", 10, 20) is None
    assert capsys.readouterr().out.count("Amount must be between 10 and 20.") == 2