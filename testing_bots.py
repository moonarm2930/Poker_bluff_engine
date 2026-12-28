from player import Player
from action import Action,ActionType
import random

class AllInBot(Player):
    def get_action(self, snapshot):
        return Action(ActionType.ALL_IN)


class ChaosBot(Player):
    """Picks a random LEGAL action (never reads other players' cards)."""
    def get_action(self, snapshot):
        legal = snapshot["legal_actions"]
        actions = legal["action_list"]
        weights = [1 if action == ActionType.ALL_IN else 5 for action in actions]
        chosen = random.choices(actions, weights=weights, k=1)[0]
        BB= snapshot["big_blind"]
        if chosen == ActionType.RAISE:
            return Action(chosen, random.randint(legal["min_raise"], legal["max_raise"]))
        if chosen == ActionType.BET:
            return Action(chosen, random.randint(BB, self.chips))
        return Action(chosen)