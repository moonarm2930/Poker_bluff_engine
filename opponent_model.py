from action import ActionType

PRIOR_STRENGTH = 5      # how many "imaginary observations" the starting guess is worth
PRIORS = {
    "enter": 0.35,           # how often a player voluntarily puts chips in pre-flop
    "preflop_raise": 0.12,   # how often their first pre-flop action is a raise
    "fold_to_bet": 0.40,     # how often they fold when facing a bet after the flop
    "aggression": 0.30,      # how often their post-flop actions are bets or raises
}


def smoothed(events, opportunities, prior, strength=PRIOR_STRENGTH):
    """A rate that starts at `prior` and moves toward the real rate as data arrives.

    estimate = (events + strength * prior) / (opportunities + strength)
    """
    if opportunities < 0 or events < 0 or events > opportunities:
        raise ValueError("events must be between 0 and opportunities")
    if not 0.0 <= prior <= 1.0:
        raise ValueError("prior must be between 0 and 1")
    if strength <= 0:
        raise ValueError("strength must be positive")
    return (events + strength * prior) / (opportunities + strength)


def is_aggressive(entry):
    """A bet or a raise. An all-in is aggressive if it put in more than a call."""
    kind = entry["action"]
    if kind in (ActionType.BET, ActionType.RAISE):
        return True
    return kind == ActionType.ALL_IN and entry["chips_committed"] > entry["to_call"]


class OpponentStats:
    """What one bot has seen of one opponent. Counts only public actions."""

    def __init__(self):
        self.preflop_hands = 0       # hands where we saw their first pre-flop action
        self.entered = 0             # ... and they put chips in voluntarily
        self.preflop_raises = 0      # ... and they raised
        self.post_actions = 0        # their actions after the flop
        self.post_aggressive = 0     # ... that were bets or raises
        self.faced_bet = 0           # times they had to pay to continue after the flop
        self.folded_to_bet = 0       # ... and folded instead

    def record_preflop(self, entry):
        self.preflop_hands += 1
        kind = entry["action"]
        if kind in (ActionType.FOLD, ActionType.CHECK):
            return
        if is_aggressive(entry):
            self.entered += 1
            self.preflop_raises += 1
        elif entry["chips_committed"] > 0:
            self.entered += 1

    def record_postflop(self, entry):
        self.post_actions += 1
        if is_aggressive(entry):
            self.post_aggressive += 1
        if entry["to_call"] > 0:
            self.faced_bet += 1
            if entry["action"] == ActionType.FOLD:
                self.folded_to_bet += 1

    def enter_rate(self):
        return smoothed(self.entered, self.preflop_hands, PRIORS["enter"])

    def preflop_raise_rate(self):
        return smoothed(self.preflop_raises, self.preflop_hands, PRIORS["preflop_raise"])

    def fold_to_bet_rate(self):
        return smoothed(self.folded_to_bet, self.faced_bet, PRIORS["fold_to_bet"])

    def aggression(self):
        return smoothed(self.post_aggressive, self.post_actions, PRIORS["aggression"])

    def style(self):
        if self.preflop_hands < 8:
            return "unknown"
        looseness = "loose" if self.enter_rate() >= 0.45 else "tight"
        attitude = "aggressive" if self.aggression() >= 0.40 else "passive"
        return f"{looseness}-{attitude}"


class OpponentTracker:
    """One bot's notebook about every other player. Built only from snapshots."""

    def __init__(self, my_name):
        self.my_name = my_name
        self.stats = {}              # opponent name -> OpponentStats
        self._following = None       # the hand number we are counting
        self._count = 0              # how many of its log entries we have counted
        self._first_preflop = set()  # who we already counted pre-flop in that hand

    def observe(self, snapshot):
        """Count everything new in the snapshot. Safe to call as often as you like."""
        current = snapshot["hand_number"]
        if current > 1 and (self._following is None or self._following < current):
            # The previous hand is finished and its complete log is available.
            # If we were following it, only the part we have not seen is counted.
            self._consume(current - 1, snapshot["previous_history"])
        self._consume(current, snapshot["action_history"])

    def _consume(self, hand, history):
        if hand != self._following:
            self._following = hand
            self._count = 0
            self._first_preflop = set()
        for entry in history[self._count:]:
            self._record(entry)
        self._count = len(history)

    def _record(self, entry):
        name = entry["player"]
        if name == self.my_name:
            return
        stats = self.stats.setdefault(name, OpponentStats())
        if entry["street"] == "preflop":
            if name not in self._first_preflop:      # only their first action counts
                self._first_preflop.add(name)
                stats.record_preflop(entry)
        else:
            stats.record_postflop(entry)

    def stats_for(self, name):
        return self.stats.get(name, OpponentStats())     # an unseen player: all priors

    def fold_to_bet_rate(self, name):
        return self.stats_for(name).fold_to_bet_rate()

    def describe(self, name):
        s = self.stats_for(name)
        return (f"Opponent: {name}\n"
                f"Estimated style: {s.style()}\n"
                f"Pre-flop participation: {s.enter_rate():.0%}\n"
                f"Raise frequency: {s.preflop_raise_rate():.0%}\n"
                f"Fold-to-bet estimate: {s.fold_to_bet_rate():.0%}\n"
                f"Observed: {s.preflop_hands} pre-flop hands, {s.faced_bet} bets faced")