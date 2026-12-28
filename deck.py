from card import Card
import random
class Deck:
    def __init__(self):
        self.cards=[]
        for rank in Card.RANKS:
            for suit in Card.input_suits:
                self.cards.append(Card(rank, suit))
    def shuffle(self):
        random.shuffle(self.cards)

    def deal_card(self):
        if len(self.cards)==0:
            raise ValueError("deck is empty,cant deal anymore")
        return self.cards.pop()

    def cards_remaining(self):
        return len(self.cards)