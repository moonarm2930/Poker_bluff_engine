import dataclasses
import io
import random
import pytest
import project
from bots import CallBot, StrategyBot
from engine import PokerEngine
from game import play_hand
from human import HumanPlayer, QuitGame
from personality import DEFAULT_LINEUP, PERSONALITIES
from project import (build_players, game_status, standings, ask_name,run_session, main, STARTING_CHIPS, SMALL_BLIND, BIG_BLIND, bluff_summary,explain_map,wants_explanations)
from action import ActionType

def feed(monkeypatch, answers):
    """Make input() return the given answers, one per prompt."""
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _="": next(it))


# ------------------------------------------------------------ build_players
def test_build_players_shape():
    players = build_players("Alex")
    assert len(players) == 6
    assert isinstance(players[0], HumanPlayer)
    assert players[0].name == "Alex"
    assert all(isinstance(p, StrategyBot) for p in players[1:])
    assert [p.name for p in players[1:]] == DEFAULT_LINEUP

def test_build_players_names_are_unique():
    names = [p.name for p in build_players("Alex")]
    assert len(set(names)) == 6

def test_build_players_chips():
    assert all(p.chips == STARTING_CHIPS for p in build_players("Alex"))
    assert all(p.chips == 500 for p in build_players("Alex", chips=500))

def test_build_players_strips_the_name():
    assert build_players("  Alex  ")[0].name == "Alex"

def test_each_bot_uses_its_own_personality():
    for bot in build_players("Alex")[1:]:
        assert bot.personality is PERSONALITIES[bot.name]
        assert bot.personality.simulations == 100

@pytest.mark.parametrize("bad", ["", "   ", "Nitpick", "Nitpick", "SHARK", " Callie "])
def test_build_players_rejects_bad_names(bad):
    with pytest.raises(ValueError):
        build_players(bad)

def test_build_players_same_seed_same_bots():
    a = build_players("Alex", seed=1)
    b = build_players("Alex", seed=1)
    c = build_players("Alex", seed=2)
    assert a[1].rng.random() == b[1].rng.random()
    assert a[2].rng.random() == b[2].rng.random()
    assert build_players("Alex", seed=1)[1].rng.random() != c[1].rng.random()

def test_bots_do_not_share_a_random_generator():
    bots = build_players("Alex", seed=1)[1:]
    assert len({id(b.rng) for b in bots}) == 5


# -------------------------------------------------------------- game_status
def test_status_playing():
    assert game_status(build_players("Alex")) == "playing"

def test_status_playing_with_one_bot_left():
    players = build_players("Alex")
    for bot in players[1:5]:
        bot.chips = 0
    assert game_status(players) == "playing"

def test_status_you_busted():
    players = build_players("Alex")
    players[0].chips = 0
    assert game_status(players) == "you_busted"      # even though the bots have chips

def test_status_you_won():
    players = build_players("Alex")
    for bot in players[1:]:
        bot.chips = 0
    assert game_status(players) == "you_won"

def test_status_no_human_counts_as_busted():
    assert game_status(build_players("Alex")[1:]) == "you_busted"


# ---------------------------------------------------------------- standings
def test_standings_lists_everyone():
    players = build_players("Alex")
    lines = standings(players).split("\n")
    assert "Chip Standings" in lines[0]
    assert len(lines) == 7                           # header + 6 players
    text = "\n".join(lines)
    for p in players:
        assert p.name in text

def test_standings_marks_busted_players():
    players = build_players("Alex")
    Wildcard_player = next(p for p in players if p.name == "Wildcard")
    Wildcard_player.chips = 0

    lines = standings(players).split("\n")
    Wildcard = next(l for l in lines if "Wildcard" in l)
    Nitpick = next(l for l in lines if "Nitpick" in l)
    
    assert "BUSTED" in Wildcard
    assert "1000 chips" in Nitpick and "BUSTED" not in Nitpick
# ----------------------------------------------------------------- ask_name
def test_ask_name_blank_gives_default(monkeypatch):
    feed(monkeypatch, [""])
    assert ask_name() == "Player"

def test_ask_name_whitespace_gives_default(monkeypatch):
    feed(monkeypatch, ["    "])
    assert ask_name() == "Player"

def test_ask_name_rejects_a_bot_name_then_accepts(monkeypatch, capsys):
    feed(monkeypatch, ["Nitpick", "Alex"])
    assert ask_name() == "Alex"
    assert "taken by a bot" in capsys.readouterr().out


# -------------------------------------------------------------- run_session
def test_session_ends_when_you_bust(monkeypatch, capsys):
    def busting_hand(engine, on_event=None):
        engine.players[0].chips = 0                  # the human loses everything
    monkeypatch.setattr(project, "play_hand", busting_hand)
    feed(monkeypatch, ["Alex", "", "n"])             # name, "press Enter", "play again? n"
    assert run_session() is False
    assert "ran out of chips" in capsys.readouterr().out

def test_session_ends_when_you_win_and_can_replay(monkeypatch, capsys):
    def winning_hand(engine, on_event=None):
        for p in engine.players[1:]:
            p.chips = 0
    monkeypatch.setattr(project, "play_hand", winning_hand)
    feed(monkeypatch, ["Alex", "", "y"])
    assert run_session() is True
    assert "won the table" in capsys.readouterr().out

def test_session_quit_raises_quitgame(monkeypatch):
    monkeypatch.setattr(project, "play_hand", lambda engine, on_event=None: None)
    feed(monkeypatch, ["Alex", "q"])
    with pytest.raises(QuitGame):
        run_session()


# --------------------------------------------------------------------- main
def run_main(monkeypatch, session):
    buffer = io.StringIO()
    monkeypatch.setattr("sys.stdout", buffer)
    monkeypatch.setattr(project, "run_session", session)
    main()
    return buffer.getvalue()

@pytest.mark.parametrize("error", [QuitGame(), KeyboardInterrupt(), EOFError()])
def test_main_exits_cleanly(monkeypatch, error):
    def session():
        raise error
    assert "Goodbye" in run_main(monkeypatch, session)

def test_main_stops_when_player_does_not_replay(monkeypatch):
    assert "Thanks for playing" in run_main(monkeypatch, lambda: False)

def test_main_replays_while_player_says_yes(monkeypatch):
    answers = iter([True, True, False])
    calls = []
    def session():
        calls.append(1)
        return next(answers)
    run_main(monkeypatch, session)
    assert len(calls) == 3


# ------------------------------------------------------------- integration
def test_one_hand_with_the_real_bots_conserves_chips():
    players = build_players("Alex", seed=1)
    players[0] = CallBot("Alex", STARTING_CHIPS)     # a bot instead of the keyboard
    for bot in players[1:]:                          # keep the test fast
        bot.personality = dataclasses.replace(bot.personality, simulations=10)
    engine = PokerEngine(players, SMALL_BLIND, BIG_BLIND)
    play_hand(engine)
    assert engine.pot == 0
    assert sum(p.chips for p in players) == 6 * STARTING_CHIPS

def test_blinds_are_sensible():
    assert 0 < SMALL_BLIND < BIG_BLIND < STARTING_CHIPS
def test_wants_explanations():
    assert wants_explanations(["--explain"]) is True
    assert wants_explanations(["--other", "--explain"]) is True
    assert wants_explanations([]) is False
    assert wants_explanations(["explain"]) is False

def test_wants_explanations_reads_the_command_line(monkeypatch):
    monkeypatch.setattr("sys.argv", ["project.py", "--explain"])
    assert wants_explanations() is True
    monkeypatch.setattr("sys.argv", ["project.py"])
    assert wants_explanations() is False

def test_explain_map_holds_only_the_bots():
    players = build_players("Alex")
    mapping = explain_map(players)
    assert list(mapping) == DEFAULT_LINEUP
    assert all(mapping[name] is bot for name, bot in zip(DEFAULT_LINEUP, players[1:]))

def test_bluff_summary_lists_every_bot():
    players = build_players("Manorom")
    players[4].bluff_count = 3                               # Wildcard
    lines = bluff_summary(players).split("\n")
    assert lines[0] == "--- Bluffs this game ---"
    assert len(lines) == 6 and "Manorom" not in "\n".join(lines)
    assert next(l for l in lines if "Wildcard" in l) == f"{'Wildcard':<10}: bluffed 3 time(s)"
    assert next(l for l in lines if "Nitpick" in l) == f"{'Nitpick':<10}: bluffed 0 time(s)"

def test_the_game_end_shows_the_bluff_summary(monkeypatch, capsys):
    def busting_hand(engine, on_event=None):
        engine.players[0].chips = 0
    monkeypatch.setattr(project, "play_hand", busting_hand)
    feed(monkeypatch, ["Alex", "", "n"])
    run_session()
    assert "Bluffs this game" in capsys.readouterr().out

def one_bot_action(engine, on_event=None):
    engine.players[1].last_reason, engine.players[1].last_equity = "pure bluff", 0.12
    on_event("action", {"player": "Nitpick", "action": ActionType.BET, "chips_committed": 50,
                        "bet_to": 50, "street": "flop", "to_call": 0, "pot": 100})
    engine.players[0].chips = 0

@pytest.mark.parametrize("argv, shown", [(["project.py", "--explain"], True), (["project.py"], False)])
def test_explain_mode_is_only_on_when_asked(monkeypatch, capsys, argv, shown):
    monkeypatch.setattr("sys.argv", argv)
    monkeypatch.setattr(project, "play_hand", one_bot_action)
    feed(monkeypatch, ["Alex", "", "n"])
    run_session()
    out = capsys.readouterr().out
    assert "Nitpick bets 50" in out
    assert ("[Nitpick: pure bluff; thinks it wins 12%]" in out) is shown