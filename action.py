from enum import Enum, auto

class ActionType(Enum):
    FOLD= auto()
    CHECK= auto()
    CALL= auto()
    BET= auto()
    RAISE= auto()
    ALL_IN= auto()
class Action():
    def __init__(self,action_type: ActionType, amount = None):
        self.action_type = action_type
        self.amount = amount