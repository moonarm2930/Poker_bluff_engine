SIZE_SENSITIVITY = 0.15     # how much a bigger bet raises the fold chance
REFERENCE_RATIO = 0.5       # the bet size (as a fraction of the pot) the stats describe
MIN_FOLD = 0.02             # never be certain that someone will call
MAX_FOLD = 0.98             # ... or certain that they will fold
BLUFF_MAX_SIZE = 0.5            # a bluff is never bigger than half the pot
REASON_UNPROFITABLE = "not enough folds expected"
REASON_HELD_BACK = "held back by the dice"
STRENGTH_FACTOR = 0.4          # an opponent who called me folds only 40% as often next time
from dataclasses import dataclass

from action import ActionType
from opponent_model import is_aggressive
def _check_money(bet, pot):
    if bet <= 0:
        raise ValueError("bet must be positive")
    if pot < 0:
        raise ValueError("pot cannot be negative")


def _check_probability(name, value):
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")


def break_even_fold(bet, pot):
    """How often a pure bluff must work to break even."""
    _check_money(bet, pot)
    return bet / (pot + bet)


def adjust_for_size(fold, bet, pot):
    """Bigger bets make people fold a little more, smaller bets a little less.

    The opponent stats describe a typical bet of half the pot (REFERENCE_RATIO)."""
    _check_probability("fold", fold)
    _check_money(bet, pot)
    ratio = bet / pot if pot > 0 else 1.0
    shifted = fold + SIZE_SENSITIVITY * (ratio - REFERENCE_RATIO)
    return max(MIN_FOLD, min(MAX_FOLD, shifted))


def combined_fold_probability(tracker, names, bet, pot):
    """The chance that EVERY named opponent folds, assuming they decide independently.
    `tracker` is anything with fold_to_bet_rate(name). No opponents: nobody can call."""
    probability = 1.0
    for name in names:
        probability *= adjust_for_size(tracker.fold_to_bet_rate(name), bet, pot)
    return probability


def bluff_ev(fold_prob, equity_if_called, bet, pot):
    """Expected profit, in chips, of betting `bet` into `pot` (one caller at most)."""
    _check_probability("fold_prob", fold_prob)
    _check_probability("equity_if_called", equity_if_called)
    _check_money(bet, pot)
    if_called = equity_if_called * (pot + 2 * bet) - bet
    return fold_prob * pot + (1 - fold_prob) * if_called


def pure_bluff_ev(fold_prob, bet, pot):
    return bluff_ev(fold_prob, 0.0, bet, pot)


def required_fold_probability(equity_if_called, bet, pot):
    """The fold chance at which the bet breaks even. 0.0 if it pays off even when called."""
    _check_probability("equity_if_called", equity_if_called)
    _check_money(bet, pot)
    if_called = equity_if_called * (pot + 2 * bet) - bet
    if if_called >= 0:
        return 0.0
    loss = -if_called
    return loss / (pot + loss)


def is_profitable_bluff(fold_prob, equity_if_called, bet, pot, margin=0.0):
    """True if the expected profit beats `margin` times the pot."""
    if margin < 0:
        raise ValueError("margin cannot be negative")
    return bluff_ev(fold_prob, equity_if_called, bet, pot) > margin * pot
# ------------------------------------------------------------------ the decision
POST_FLOP = ("flop", "turn", "river")
CALLED_EQUITY_FACTOR = 0.75     # callers hold better hands than random ones
MIN_EV_MARGIN = 0.05            # the bluff must earn at least this fraction of the pot
WEIGHT_FOLD = 0.4
WEIGHT_FEW = 0.3
WEIGHT_STORY = 0.3
DRAW_BONUS = 0.15
NEUTRAL_STORY = 0.5


@dataclass(frozen=True)
class BluffDecision:
    fire: bool
    reason: str
    kind: str = ""                 # "pure bluff" or "semi-bluff"
    amount: int = 0
    ev: float = 0.0
    fold_probability: float = 0.0
    probability: float = 0.0       # the chance the bot fires, once the gates are passed


def story_score(history, my_name):
    """Share of MY actions this hand that were bets or raises. 0.5 if I have not acted."""
    mine = [entry for entry in history if entry["player"] == my_name]
    if not mine:
        return NEUTRAL_STORY
    return sum(1 for entry in mine if is_aggressive(entry)) / len(mine)


def few_opponents_score(opponents):
    if opponents < 1:
        raise ValueError("need at least one opponent")
    return 1.0 / opponents


def fold_margin_score(fold_probability, called_equity, bet, pot):
    """0 at the break-even fold chance, 1 when the opponents always fold."""
    required = required_fold_probability(called_equity, bet, pot)
    if fold_probability <= required:
        return 0.0
    return (fold_probability - required) / (1.0 - required)


def bluff_score(fold_margin, few, story, has_draw):
    for name, value in (("fold_margin", fold_margin), ("few", few), ("story", story)):
        _check_probability(name, value)
    score = WEIGHT_FOLD * fold_margin + WEIGHT_FEW * few + WEIGHT_STORY * story
    if has_draw:
        score += DRAW_BONUS
    return min(1.0, score)


def _no(reason, **info):
    return BluffDecision(False, reason, **info)


def decide_bluff(equity, opponent_names, history, my_name, street, pot, legal,
                 personality, tracker, has_draw, rng):
    """Decide whether to bet as a bluff. `legal` is snapshot["legal_actions"].

    Uses only public information plus the bot's own estimates: no hole cards of anyone."""
    if street not in POST_FLOP:
        return _no("not a post-flop spot")
    if not opponent_names:
        return _no("nobody to bluff")
    if ActionType.BET not in legal["action_list"]:
        return _no("cannot bet here")
    if personality.bluffiness <= 0:
        return _no("personality never bluffs")
    fair = 1.0 / (len(opponent_names) + 1)
    if equity >= fair:
        return _no("hand has showdown value")

    size = min(personality.bet_size, BLUFF_MAX_SIZE)
    amount = max(legal["min_bet"], min(legal["max_bet"], round(size * pot)))
    called = equity * CALLED_EQUITY_FACTOR
    fold = combined_fold_probability(tracker, opponent_names, amount, pot)
    ev = bluff_ev(fold, called, amount, pot)
    if not is_profitable_bluff(fold, called, amount, pot, MIN_EV_MARGIN):
        return _no(REASON_UNPROFITABLE, amount=amount, ev=ev, fold_probability=fold)

    score = bluff_score(fold_margin_score(fold, called, amount, pot),
                        few_opponents_score(len(opponent_names)),
                        story_score(history, my_name), has_draw)
    probability = personality.bluffiness * score
    kind = "semi-bluff" if has_draw else "pure bluff"
    if rng.random() >= probability:
        return BluffDecision(False, REASON_HELD_BACK, kind, amount, ev, fold, probability)
    return BluffDecision(True, kind, kind, amount, ev, fold, probability)
def opponents_who_showed_strength(history, my_name):
    """Opponents who put chips in after one of my bets or raises on the same street
    (they called or raised me). The history is in the order things happened."""
    strong = set()
    my_aggression_streets = set()
    for entry in history:
        if entry["player"] == my_name:
            if is_aggressive(entry):
                my_aggression_streets.add(entry["street"])
        elif (entry["street"] in my_aggression_streets
              and entry["action"] != ActionType.FOLD
              and entry["chips_committed"] > 0):
            strong.add(entry["player"])
    return strong


class ShownStrength:
    """A view of a tracker in which some opponents have shown strength:
    they called or raised a bet of mine, so they fold less to the next one."""

    def __init__(self, tracker, strong_names, factor=STRENGTH_FACTOR):
        if not 0.0 <= factor <= 1.0:
            raise ValueError("factor must be between 0 and 1")
        self.tracker = tracker
        self.strong = set(strong_names)
        self.factor = factor

    def fold_to_bet_rate(self, name):
        rate = self.tracker.fold_to_bet_rate(name)
        return rate * self.factor if name in self.strong else rate