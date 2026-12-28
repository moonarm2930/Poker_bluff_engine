class Card:
    input_suits=['spade','heart','diamond','club']
    SUITS = ['♠', '♥', '♦', '♣']
    suit_map = dict(zip(input_suits,SUITS))
    RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
    def __init__(self, rank, suit):
        rank = str(rank).strip().upper()
        suit = str(suit).strip().lower()
        if rank not in Card.RANKS or suit not in Card.input_suits:
                raise ValueError("Invalid rank or suit entered. Please try again.")
        self.value = Card.RANKS.index(rank)
        self.rank = rank
        self.suit = suit
    def __repr__(self):
        return f"Card(rank ={self.rank!r}, suit ={self.suit!r})"
    
    def __str__(self):
        return f"{self.rank}{Card.suit_map[self.suit]}"

    def __eq__(self,other):
        if not isinstance(other , Card):
             return NotImplemented
        return (self.rank, self.suit) == (other.rank,other.suit)
    def __hash__(self):
         return hash((self.rank,self.suit))