import random, time
from helper import hand
from probability import win_probability
win_probability(hand("AS KD"), hand("2C 7H 9D"), 5, 10, random.Random(0))   # warm-up
for sims in (30, 100, 200):
    start = time.perf_counter()
    for seed in range(20):
        win_probability(hand("AS KD"), hand("2C 7H 9D"), 5, sims, random.Random(seed))
    ms = (time.perf_counter() - start) / 20 * 1000
    print(f"{sims} simulations, 5 opponents: {ms:.1f} ms per call")