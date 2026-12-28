import random

from action import Action, ActionType
from bluffing import (REASON_HELD_BACK, REASON_UNPROFITABLE, ShownStrength, decide_bluff,
                      opponents_who_showed_strength)
from draws import has_draw
from opponent_model import OpponentTracker
from player import Player, PlayerStates
from probability import win_probability
from strategy import choose_action, count_opponents, opponent_names
BB = 30
class CallBot(Player):
    def __init__(self,name,chips):
        super().__init__(name,chips)
    def get_action(self,snapshot):
        legal_actions= snapshot.get("legal_actions", {}).get("action_list", [])
        if ActionType.CHECK in legal_actions:
            return Action(ActionType.CHECK)
        if ActionType.CALL in legal_actions:
            return Action(ActionType.CALL)
        if ActionType.FOLD in legal_actions:
            return Action(ActionType.FOLD)
        raise ValueError(f"No valid fallback action available. Received legal_actions: {legal_actions}")

REASONS = {ActionType.FOLD: "fold", ActionType.CHECK: "check", ActionType.CALL: "call",
           ActionType.BET: "value bet", ActionType.RAISE: "raise", ActionType.ALL_IN: "all-in"}


class StrategyBot(Player):
    def __init__(self, name, chips, personality, rng=None):
        super().__init__(name, chips)
        self.personality = personality
        self.rng = rng if rng is not None else random.Random()
        self.tracker = OpponentTracker(name)     # this bot's own notebook about the others
        self.bluff_hand = None                   
        self.bluff_count = 0
        self.last_reason = ""                    
        self.last_decision = None
        self.last_equity = None

    def get_action(self, snapshot):
        self.tracker.observe(snapshot)
        equity = win_probability(snapshot["hand"], snapshot["community_cards"],
                                 count_opponents(snapshot), self.personality.simulations, self.rng)
        self.last_equity = equity
        hand_number = snapshot["hand_number"]
        bluffed_before = self.bluff_hand == hand_number       # a bluff earlier in THIS hand

        decision = self._bluff_decision(snapshot, equity)
        self.last_decision = decision
        if decision is not None and decision.fire:
            self.bluff_hand = hand_number
            self.bluff_count += 1
            self.last_reason = decision.reason                # "pure bluff" or "semi-bluff"
            return Action(ActionType.BET, decision.amount)

        action = choose_action(snapshot, equity, self.personality, self.rng)
        self.last_reason = self._explain(action, decision, bluffed_before)
        return action

    def _bluff_decision(self, snapshot, equity):
        if opponent_names(snapshot, (PlayerStates.ALL_IN,)):
            return None                                       # an all-in player can never fold
        history = snapshot["action_history"]
        strong = opponents_who_showed_strength(history, self.name)
        view = ShownStrength(self.tracker, strong)            # Step 8: those who called me fold less
        draw = has_draw(snapshot["hand"], snapshot["community_cards"])
        return decide_bluff(equity, opponent_names(snapshot), history, self.name,
                            snapshot["street"], snapshot["pot_size"], snapshot["legal_actions"],
                            self.personality, view, draw, self.rng)

    def _explain(self, action, decision, bluffed_before):
        if bluffed_before and action.action_type == ActionType.FOLD:
            return "abandoned bluff"                          # Step 8: pressure after my bluff
        if bluffed_before and decision is not None and decision.reason == REASON_UNPROFITABLE:
            return "gave up the bluff"                        # Step 8: the numbers turned
        if decision is not None and decision.reason == REASON_HELD_BACK:
            return "check (bluff held back)"
        return REASONS[action.action_type]
