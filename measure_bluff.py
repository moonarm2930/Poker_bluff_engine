"""Measures how the five personalities bluff.
    python measure_bluffs.py [hands] [seed]
Stacks are reset before every hand, so nobody is missing because of an early bust-out.
This file is not a test: pytest does not collect it."""
import dataclasses
import random
import sys
from collections import Counter

from bots import StrategyBot
from engine import PokerEngine
from game import play_hand
from personality import DEFAULT_LINEUP, PERSONALITIES


def measure(hands=300, seed=1, simulations=10):
    rng = random.Random(seed)
    bots = [StrategyBot(name, 1000,
                        dataclasses.replace(PERSONALITIES[name], simulations=simulations),
                        random.Random(rng.random())) for name in DEFAULT_LINEUP]
    engine = PokerEngine(bots, 10, 20)
    bluff_hands, won_pot, net = Counter(), Counter(), Counter()
    for _ in range(hands):
        for bot in bots:
            bot.chips = 1000
        result = play_hand(engine)
        winners = {p.name for p in result["winners"]}
        for bot in bots:
            net[bot.name] += bot.chips - 1000
            if bot.bluff_hand == engine.hand_number:       # it bluffed in this hand
                bluff_hands[bot.name] += 1
                won_pot[bot.name] += bot.name in winners
    return bots, bluff_hands, won_pot, net


def report(hands, seed):
    bots, bluff_hands, won_pot, net = measure(hands, seed)
    print(f"{hands} hands, seed {seed}, stacks reset every hand\n")
    print(f"{'bot':9}{'bluffiness':>11}{'bluff hands':>13}{'per 100':>9}"
          f"{'bluffs':>8}{'won pot':>9}{'net chips':>11}")
    for bot in bots:
        n = bluff_hands[bot.name]
        print(f"{bot.name:9}{bot.personality.bluffiness:>11.2f}{n:>13}{100 * n / hands:>9.1f}"
              f"{bot.bluff_count:>8}{won_pot[bot.name]:>9}{net[bot.name]:>11}")
    total = sum(bluff_hands.values())
    print(f"\n{total} hands contained a bluff, out of {hands * len(bots)} bot-hands")


if __name__ == "__main__":
    hands = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    report(hands, seed)