import sys
import random
from bots import StrategyBot
from personality import PERSONALITIES,DEFAULT_LINEUP
from human import HumanPlayer, QuitGame
from engine import PokerEngine
from game import play_hand
from cli import make_printer

STARTING_CHIPS = 1000
SMALL_BLIND, BIG_BLIND = 10, 20

def build_players(name, chips=STARTING_CHIPS, seed=None):
    """Return the human followed by the five personality bots."""
    name = name.strip()
    if not name:
        raise ValueError("Name cannot be blank")
    if name.lower() in (n.lower() for n in DEFAULT_LINEUP):
        raise ValueError(f"Name {name!r} is taken by a bot")
    human = HumanPlayer(name, chips)
    seeder = random.Random(seed)
    bots = [StrategyBot(n, chips, PERSONALITIES[n], random.Random(seeder.random()))
            for n in DEFAULT_LINEUP]
    return [human] + bots

def game_status(players):
    """Return 'playing', 'you_busted' or 'you_won' based on remaining chips."""
    human = next((p for p in players if isinstance(p, HumanPlayer)), None)
    if human is None or human.chips <= 0:
        return "you_busted"
    if not any(p.chips > 0 for p in players if p is not human):
        return "you_won"
    return "playing"


def standings(players):
    """Return a printable summary of every stack."""
    lines = ["--- Chip Standings ---"]
    for p in players:
        status = f"{p.chips} chips" if p.chips > 0 else "BUSTED"
        lines.append(f"{p.name:<10}: {status}")
    return "\n".join(lines)


def ask_name():
    while True:
        name = input("Enter your name (default: Player): ").strip() or "Player"
        try:
            build_players(name)
            return name
        except ValueError as error:
            print(error)
def wants_reveal(argv=None):
    return "--show-all" in (sys.argv[1:] if argv is None else argv)

def run_session():
    """Play one game. Return True if the user wants to play again."""
    players = build_players(ask_name())
    engine = PokerEngine(players, SMALL_BLIND, BIG_BLIND)
    explain = explain_map(players) if wants_explanations() else None
    printer = make_printer(players[0], explain, players if wants_reveal() else None)
    while True:
        status = game_status(players)
        if status == "you_busted":
            print("\nYou ran out of chips. Game over!")
            break
        if status == "you_won":
            print("\nAll opponents are broke. You won the table!")
            break
        play_hand(engine, on_event=printer)
        print("\n" + standings(players) + "\n")
        if input("Press Enter to continue or 'q' to quit: ").strip().lower() == "q":
            print("\n" + bluff_summary(players))
            raise QuitGame
    print("\n" + bluff_summary(players))
    return input("\nPlay again? (y/n): ").strip().lower() == "y"
def wants_explanations(argv=None):
    """True if the program was started with --explain."""
    return "--explain" in (sys.argv[1:] if argv is None else argv)


def explain_map(players):
    """The bots by name, for the explain mode."""
    return {p.name: p for p in players if isinstance(p, StrategyBot)}


def bluff_summary(players):
    """A printable count of how often each bot bluffed this game."""
    lines = ["--- Bluffs this game ---"]
    for p in players:
        if isinstance(p, StrategyBot):
            lines.append(f"{p.name:<10}: bluffed {p.bluff_count} time(s)")
    return "\n".join(lines)

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        while run_session():
            pass
        print("Thanks for playing!")
    except (QuitGame, KeyboardInterrupt, EOFError):
        print("\nExiting game. Goodbye!")


if __name__ == "__main__":
    main()
