from collections import Counter
from itertools import combinations

STRAIGHT_FLUSH = 8
FOUR_OF_A_KIND = 7
FULL_HOUSE = 6
FLUSH = 5
STRAIGHT = 4
THREE_OF_A_KIND = 3
TWO_PAIR = 2
ONE_PAIR = 1
HIGH_CARD = 0
SINGULAR = ["Two","Three","Four","Five","Six","Seven","Eight","Nine","Ten","Jack","Queen","King","Ace",]

PLURAL = ["Twos","Threes","Fours","Fives","Sixes","Sevens","Eights","Nines","Tens","Jacks","Queens","Kings","Aces",]


def group_values(values):
    pairs = sorted(Counter(values).items(), key=lambda p: (p[1], p[0]), reverse=True)
    counts = [count for value, count in pairs]
    ordered_values = [value for value, count in pairs]
    return counts , ordered_values
def evaluate_5(cards):
    if len(cards) != 5:
        raise ValueError("A hand needs exactly 5 cards")
    if len({(c.rank, c.suit) for c in cards}) != 5:
        raise ValueError("Duplicate card in hand")
    values = [c.value for c in cards]
    suits = [c.suit for c in cards]
    flush = is_flush(suits)
    high = straight_high(values)
    counts, ordered_values = group_values(values)
    if flush and high is not None:
        return (STRAIGHT_FLUSH,(high,))
    if counts == [4, 1]:
        return (FOUR_OF_A_KIND, tuple(ordered_values))
    elif counts == [3, 2]:
        return (FULL_HOUSE, tuple(ordered_values))
    elif flush:
        return (FLUSH, tuple(ordered_values))
    elif high != None:
        return (STRAIGHT,(high,))
    elif counts == [3, 1, 1]:
        return (THREE_OF_A_KIND, tuple(ordered_values))
    elif counts == [2, 2, 1]:
        return (TWO_PAIR, tuple(ordered_values))
    elif counts == [2, 1, 1, 1]:
        return (ONE_PAIR, tuple(ordered_values))
    else:
        return (HIGH_CARD, tuple(ordered_values))
def straight_high(values):
    unique = set(values)
    if len(unique) != 5:
        return None
    if unique == {12, 0, 1, 2, 3}:
        return 3
    if max(unique) - min(unique) == 4:
        return max(unique)
    return None
def is_flush(suits):
    return len(set(suits)) == 1
def best_hand(cards):
    if len(cards) < 5 or len(cards) > 7:
        raise ValueError("A hand needs between 5 and 7 cards")
    if len([(c.rank, c.suit) for c in cards]) != len({(c.rank, c.suit) for c in cards}):
        raise ValueError("Duplicate card in hand")
        
    return max(evaluate_5(list(combo)) for combo in combinations(cards, 5))
def describe_hand(score):
    category , tiebreakers = score
    first = tiebreakers[0]
    if category == HIGH_CARD:
        return f"{SINGULAR[first]}-high"
    if category == ONE_PAIR:
        return f"Pair of {PLURAL[first]}"
    if category == TWO_PAIR:
        second = tiebreakers[1]
        return f"Two Pair, {PLURAL[first]} and {PLURAL[second]}"
    if category == THREE_OF_A_KIND:
        return f"Three of a Kind, {PLURAL[first]}"
    if category ==STRAIGHT:
        return f"{SINGULAR[first]}-high straight"
    if category ==FLUSH:
        return f"{SINGULAR[first]}-high flush"
    if category ==FULL_HOUSE:
        second = tiebreakers[1]
        return f"{PLURAL[first]} full of {PLURAL[second]}"
    if category ==FOUR_OF_A_KIND:
        return f"Four of a Kind, {PLURAL[first]}"
    if category == STRAIGHT_FLUSH:
        if first == 12:
            return "Royal Flush"
        return f"{SINGULAR[first]}-high straight flush"
    else:
        raise ValueError("Problematic hand,cant be identified!")