from enum import Enum,auto
class Player:
    def __init__(self,name,chips):
        self.name=name
        self.hand=[]
        self.state = PlayerStates.ACTIVE
        self.chips=chips
        self.current_bet= 0
        self.total_contribution = 0
    def receive_card(self,card):
        self.hand.append(card)
    def clear_hand(self):
        self.hand=[]
        self.current_bet = 0
        self.total_contribution = 0
        self.state = PlayerStates.ACTIVE
    def get_action(self,snapshot):
        raise NotImplementedError("Subclass must implement get_action")
        
class PlayerStates(Enum):
    ACTIVE=auto()
    ALL_IN=auto()
    OUT=auto()
    