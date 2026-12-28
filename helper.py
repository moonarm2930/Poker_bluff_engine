from card import Card
SUIT_LETTERS = {"S": "spade", "H": "heart", "D": "diamond", "C": "club"}
def hand(text):
    cards=[]
    for token in text.split():
        rank = token[:-1]
        suit =SUIT_LETTERS[token[-1].upper()]
        cards.append(Card(rank,suit))
    return cards