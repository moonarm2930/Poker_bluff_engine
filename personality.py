from dataclasses import dataclass


def _check_range(field, value, low, high):
    if not (low <= value <= high):
        raise ValueError(f"{field} must be between {low} and {high}, got {value}")


@dataclass(frozen=True)
class Personality:
    name: str
    tightness: float
    aggression: float
    bet_size: float
    multiway_caution: float
    simulations: int = 100
    style: str = ""
    bluffiness: float = 0.0

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("name cannot be empty")
        _check_range("tightness", self.tightness, 0.0, 0.2)
        _check_range("aggression", self.aggression, 0.0, 1.0)
        _check_range("multiway_caution", self.multiway_caution, 0.0, 0.1)
        _check_range("bluffiness", self.bluffiness, 0.0, 1.0)      # <- new
        if not (0 < self.bet_size <= 2.0):
            raise ValueError(f"bet_size must be above 0 and at most 2.0, got {self.bet_size}")
        if isinstance(self.simulations, bool) or not isinstance(self.simulations, int) \
                or self.simulations < 1:
            raise ValueError(f"simulations must be an integer of at least 1, got {self.simulations!r}")


PERSONALITIES = {
    "Nitpick":    Personality("Nitpick",    0.10, 0.25, 0.50, 0.03, style="tight-passive",    bluffiness=0.05),
    "Shark":    Personality("Shark",    0.08, 0.70, 0.75, 0.03, style="tight-aggressive", bluffiness=0.30),
    "Callie":   Personality("Callie",   0.00, 0.20, 0.50, 0.00, style="loose-passive",    bluffiness=0.05),
    "Wildcard": Personality("Wildcard", 0.01, 0.80, 1.00, 0.01, style="loose-aggressive", bluffiness=0.60),
    "Dusty":    Personality("Dusty",    0.05, 0.50, 0.70, 0.02, style="balanced",         bluffiness=0.25),
}

DEFAULT_LINEUP = ["Nitpick", "Shark", "Callie", "Wildcard", "Dusty"]


def get_personality(name):
    try:
        return PERSONALITIES[name]
    except KeyError:
        raise ValueError(f"Unknown personality {name!r}. Choose from {list(PERSONALITIES)}")