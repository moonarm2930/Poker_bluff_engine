from player import Player
from cli import format_table,format_options  
from action import ActionType , Action
class QuitGame(Exception):
    """Raised when the human types q. project.main catches it"""
COMMANDS = {"f":ActionType.FOLD,"k":ActionType.CHECK,"c":ActionType.CALL,"b":ActionType.BET,"r":ActionType.RAISE,"a":ActionType.ALL_IN}
class HumanPlayer(Player):
    def __init__(self,name,chips):
        super().__init__(name,chips)

    def get_action(self, snapshot):
        legal= snapshot["legal_actions"]
        allowed= legal["action_list"]
        if not allowed:
            raise ValueError("Human asked to act with no legal actions")
        print()
        print (format_table(snapshot))
        print (format_options(snapshot))

        while True:
            command = input("Your move(q to quit): ").strip().lower()
            if command == "q":
                raise QuitGame
            action_type = COMMANDS.get(command)
            if action_type is None:
                print("Unknown Command.")
                continue
            if action_type not in allowed:
                print(f"{action_type.name} is not allowed right now.")
                continue
            if action_type == ActionType.BET:
                amount = self._ask_amount("Bet amount", legal["min_bet"], legal["max_bet"])
                if amount is None:
                    continue
                return Action(ActionType.BET, amount)

            if action_type == ActionType.RAISE:
                highest = snapshot["highest_bet"]
                target = self._ask_amount(
                    "Raise to",
                    highest + legal["min_raise"],
                    highest + legal["max_raise"],
                )
                if target is None:
                    continue
                return Action(ActionType.RAISE, target - highest)

            if action_type == ActionType.ALL_IN:
                answer = input(f"All-in with {self.chips} chips? (y/n): ").strip().lower()
                if answer != "y":
                    continue

            return Action(action_type)

    def _ask_amount(self, prompt, low, high):
        """Return a valid integer in [low, high], or None if the player cancels."""
        while True:
            text = input(f"{prompt} ({low}-{high}, x to cancel): ").strip().lower()
            if text in ("", "x"):
                return None
            try:
                value = int(text)
            except ValueError:
                print("Please enter a whole number.")
                continue
            if low <= value <= high:
                return value
            print(f"Amount must be between {low} and {high}.")