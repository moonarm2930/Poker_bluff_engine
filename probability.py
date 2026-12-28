import random
from deck import Deck
from evaluator import best_hand

def win_probability(hole_cards, board, num_opponents, simulations, rng=None):
    known = list(hole_cards) + list(board)
    if len(hole_cards) != 2 or len(board) not in (0, 3, 4, 5):
        raise ValueError("Need 2 hole cards and a board of 0, 3, 4 or 5 cards")
    if num_opponents < 1 or simulations < 1:
        raise ValueError("Need at least 1 opponent and 1 simulation")
    if len(set(known)) != len(known):
        raise ValueError("Duplicate card among hole cards and board")
    if rng is None:
        rng = random.Random()
    unseen = [c for c in Deck().cards if c not in known]
    missing_board = 5 - len(board)
    needed = missing_board + 2 * num_opponents
    if needed > len(unseen):
        raise ValueError("Too many opponents for the cards left")
    score_total = 0.0
    for _ in range(simulations):
        extra, opponents = deal_one(unseen,missing_board,num_opponents,rng)
        full_board = list(board) + extra
        my_score = best_hand(list(hole_cards)+full_board)
        opp_scores = [best_hand(h+full_board) for h in opponents]
        best_opp = max(opp_scores)
        if my_score > best_opp:
            score_total = score_total + 1
        elif my_score == best_opp:
            score_total = score_total + 1/(1+opp_scores.count(best_opp))
    return score_total/simulations
def deal_one(unseen, missing_board, num_opponents, rng):
    needed = missing_board + 2 * num_opponents
    drawn = rng.sample(unseen, needed)
    extra_board = drawn[:missing_board]
    opponent_hands = []
    for i in range(num_opponents):
        start = missing_board + 2 * i
        opponent_hands.append(drawn[start:start + 2])
    return extra_board, opponent_hands