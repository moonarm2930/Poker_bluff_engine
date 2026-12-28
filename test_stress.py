import dataclasses
import random
import time
from collections import Counter
import pytest
from action import ActionType
from bots import CallBot, StrategyBot
from card import Card
from engine import PokerEngine
from game import play_hand
from personality import DEFAULT_LINEUP, PERSONALITIES
from testing_bots import AllInBot, ChaosBot

SB, BB = 10, 20


# ------------------------------------------------------------ checking helpers
def cards_in(obj):
    """Every Card found anywhere inside nested dicts, lists, tuples and sets."""
    if isinstance(obj, Card):
        return [obj]
    if isinstance(obj, dict):
        return [c for item in list(obj.keys()) + list(obj.values()) for c in cards_in(item)]
    if isinstance(obj, (list, tuple, set)):
        return [c for item in obj for c in cards_in(item)]
    return []


class CheckedBot(StrategyBot):
    """A StrategyBot that checks every decision it makes, while the game runs."""
    peers = None          # set by table(): the whole list of players

    def get_action(self, snapshot):
        legal = snapshot["legal_actions"]

        # the information boundary: nobody else's cards may be in the snapshot
        seen = cards_in(snapshot)
        for other in self.peers or []:
            if other is not self:
                for card in other.hand:
                    assert card not in seen, f"{self.name} was shown {card} from {other.name}"

        action = super().get_action(snapshot)

        kind = action.action_type
        assert kind in legal["action_list"], (
            f"{self.name} chose {kind.name} but only {[a.name for a in legal['action_list']]} "
            f"were legal on the {snapshot['street']}")
        if kind == ActionType.BET:
            assert legal["min_bet"] <= action.amount <= legal["max_bet"]
        elif kind == ActionType.RAISE:
            assert legal["min_raise"] <= action.amount <= legal["max_raise"]
        else:
            assert action.amount is None
        return action


def cheap(name):
    """A preset with 10 simulations instead of 100, so the stress runs stay fast."""
    return dataclasses.replace(PERSONALITIES[name], simulations=10)

def strategy_bot(name, chips, seed):
    return CheckedBot(name, chips, cheap(name), random.Random(seed))

def table(players):
    for p in players:
        p.peers = players
    return PokerEngine(players, SB, BB), players

def run(engine, players, start_chips, hands):
    """Play `hands` hands. If fewer than 2 players have chips, everybody is
    reset to start_chips (a new game). Checks the rules after every hand."""
    total = sum(start_chips)
    counts = Counter()
    restarts = 0
    for number in range(1, hands + 1):
        if sum(1 for p in players if p.chips > 0) < 2:
            for p, chips in zip(players, start_chips):
                p.chips = chips
            restarts += 1
        play_hand(engine)
        assert engine.pot == 0, f"hand {number}: pot is {engine.pot}"
        assert sum(p.chips for p in players) == total, f"hand {number}: chips were created or lost"
        assert all(p.chips >= 0 for p in players), f"hand {number}: negative stack"
        for entry in engine.action_history:
            counts[entry["action"]] += 1
    return counts, restarts


# ------------------------------------------------------------ the five personalities
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_five_personalities_play_legally(seed):
    random.seed(seed)
    players = [strategy_bot(name, 300, seed * 10 + i) for i, name in enumerate(DEFAULT_LINEUP)]
    engine, players = table(players)
    counts, _ = run(engine, players, [300] * 5, 40)
    assert counts[ActionType.FOLD] > 0
    assert counts[ActionType.CALL] > 0
    assert counts[ActionType.RAISE] + counts[ActionType.BET] > 0


# ------------------------------------------------------------ hostile opponents
@pytest.mark.parametrize("seed", [1, 2])
def test_strategy_bots_survive_hostile_opponents(seed):
    random.seed(seed)
    players = [
        strategy_bot("Nitpick", 300, seed),
        strategy_bot("Shark", 300, seed + 1),
        strategy_bot("Wildcard", 300, seed + 2),
        ChaosBot("Chaos", 300),
        AllInBot("AllIn", 300),
        CallBot("Caller", 300),
    ]
    engine, players = table(players)
    counts, _ = run(engine, players, [300] * 6, 40)
    assert counts[ActionType.ALL_IN] > 0          # the all-in bot really did shove


# ------------------------------------------------------------ uneven and tiny stacks
@pytest.mark.parametrize("seed", [1, 2])
def test_uneven_stacks_with_short_blinds(seed):
    random.seed(seed)
    chips = [15, 40, 300, 1000, 5000]             # 15 chips can't even pay the big blind
    players = [strategy_bot(name, c, seed * 7 + i)
               for i, (name, c) in enumerate(zip(DEFAULT_LINEUP, chips))]
    engine, players = table(players)
    run(engine, players, chips, 30)


def test_heads_up_with_four_busted_seats():
    random.seed(4)
    chips = [300, 0, 0, 300, 0, 0]
    names = ["Nitpick", "Shark", "Callie", "Wildcard", "Dusty", "Nitpick"]
    players = [CheckedBot(f"{n}{i}", c, cheap(n), random.Random(i))
               for i, (n, c) in enumerate(zip(names, chips))]
    engine, players = table(players)
    run(engine, players, chips, 20)


# ------------------------------------------------------------ repeatability
def play_and_record(seed):
    random.seed(seed)
    players = [strategy_bot(name, 300, seed * 10 + i) for i, name in enumerate(DEFAULT_LINEUP)]
    engine, players = table(players)
    log = []
    for _ in range(12):
        if sum(1 for p in players if p.chips > 0) < 2:
            break
        play_hand(engine)
        log.append((
            tuple(p.chips for p in players),
            [(e["player"], e["action"], e["chips_committed"]) for e in engine.action_history],
        ))
    return log

def test_same_seed_gives_the_identical_game():
    assert play_and_record(5) == play_and_record(5)

def test_different_seeds_give_different_games():
    assert play_and_record(5) != play_and_record(6)


# ------------------------------------------------------------ do the styles really differ?
def preflop_stats(hands, seed):
    """First pre-flop decision of every bot. Stacks are reset before EVERY hand,
    otherwise bots that went bust early would be missing from the numbers."""
    random.seed(seed)
    bots = [strategy_bot(name, 1000, seed * 100 + i) for i, name in enumerate(DEFAULT_LINEUP)]
    players = [CallBot("Filler", 1000)] + bots
    engine, players = table(players)
    stats = {name: Counter() for name in DEFAULT_LINEUP}
    for _ in range(hands):
        for p in players:
            p.chips = 1000
        play_hand(engine)
        done = set()
        for entry in engine.action_history:
            name = entry["player"]
            if entry["street"] != "preflop" or name not in stats or name in done:
                continue
            done.add(name)
            stats[name]["acted"] += 1
            kind = entry["action"]
            if kind == ActionType.FOLD:
                stats[name]["fold"] += 1
            elif kind in (ActionType.RAISE, ActionType.BET, ActionType.ALL_IN):
                stats[name]["raise"] += 1
    return stats

def test_personalities_really_play_differently():
    hands = 300
    stats = preflop_stats(hands, seed=11)
    fold = {n: stats[n]["fold"] / stats[n]["acted"] for n in DEFAULT_LINEUP}
    rais = {n: stats[n]["raise"] / stats[n]["acted"] for n in DEFAULT_LINEUP}
    report = "\n" + "\n".join(
        f"  {n:9} acted {stats[n]['acted']:3}  fold {fold[n]:4.0%}  raise {rais[n]:4.0%}"
        for n in DEFAULT_LINEUP)

    for name in DEFAULT_LINEUP:                   # every bot took part in nearly every hand
        assert stats[name]["acted"] >= 0.8 * hands, report

    tight, loose = ("Nitpick", "Shark"), ("Callie", "Wildcard")
    assert min(fold[n] for n in tight) >= max(fold[n] for n in loose) + 0.05, report

    others = [n for n in DEFAULT_LINEUP if n != "Wildcard"]
    assert rais["Wildcard"] >= max(rais[n] for n in others) + 0.04, report
    assert rais["Wildcard"] >= rais["Nitpick"] + 0.08, report


# ------------------------------------------------------------ speed with the real settings
def test_a_real_hand_with_default_settings_is_not_too_slow():
    players = [CallBot("Me", 1000)] + [
        StrategyBot(name, 1000, PERSONALITIES[name], random.Random(i))
        for i, name in enumerate(DEFAULT_LINEUP)]
    engine = PokerEngine(players, SB, BB)
    start = time.perf_counter()
    play_hand(engine)
    elapsed = time.perf_counter() - start
    assert elapsed < 20, f"one hand took {elapsed:.1f}s; lower `simulations` in the presets"
KNOWN_REASONS = {"fold", "check", "call", "value bet", "raise", "all-in", "pure bluff",
                 "semi-bluff", "abandoned bluff", "gave up the bluff", "check (bluff held back)"}

class ReasonCheckedBot(CheckedBot):
    """Also checks that every decision comes with a known explanation."""
    def get_action(self, snapshot):
        action = super().get_action(snapshot)
        assert self.last_reason in KNOWN_REASONS, self.last_reason
        return action

@pytest.mark.parametrize("seed", [1, 2])
def test_bluffing_bots_play_legally_heads_up_and_multiway(seed):
    random.seed(seed)
    wild = [dataclasses.replace(PERSONALITIES[n], simulations=10, bluffiness=1.0) for n in DEFAULT_LINEUP]
    for size in (2, 5):                                       # heads-up and a full table
        players = [ReasonCheckedBot(f"B{i}", 300, wild[i], random.Random(seed * 10 + i))
                   for i in range(size)]
        engine, players = table(players)
        run(engine, players, [300] * size, 60)
        assert all(p.bluff_count >= 0 for p in players)