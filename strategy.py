from player import PlayerStates
from action import Action, ActionType
FALLBACKS = {
    ActionType.BET:   [ActionType.BET, ActionType.CHECK, ActionType.CALL, ActionType.FOLD],
    ActionType.RAISE: [ActionType.RAISE, ActionType.CALL, ActionType.CHECK, ActionType.FOLD],
    ActionType.CALL:  [ActionType.CALL, ActionType.CHECK, ActionType.FOLD],
    ActionType.CHECK: [ActionType.CHECK, ActionType.CALL, ActionType.FOLD],
    ActionType.FOLD:  [ActionType.FOLD, ActionType.CHECK, ActionType.CALL],
}
VALUE_EDGE = 0.12
POSITION_BONUS = 0.03
IMPLIED_CALLER_FACTOR = 0.5   
CAUTION_SCALE = 0.25 
def required_equity(to_call, pot):
    if to_call < 0 or pot < 0:
        raise ValueError("to_call and pot cannot be negative")
    if to_call == 0:
        return 0.0
    return to_call / (pot + to_call)
def position_value(snapshot):
    seats = len(snapshot["players_data"])
    dealer = snapshot["dealer_position"]
    my_seat = snapshot["seat"]
    active = [r["position"] for r in snapshot["players_data"].values()
              if r["state"] == PlayerStates.ACTIVE]
    if my_seat not in active:
        raise ValueError("Player is not active")
    if len(active) == 1:
        return 1.0
    order = sorted(active, key=lambda s: (s - dealer - 1) % seats)
    return order.index(my_seat) / (len(active) - 1)
def count_opponents(snapshot):
    me = snapshot["seat"]
    return sum(1 for r in snapshot["players_data"].values()
               if r["position"] != me and r["state"] != PlayerStates.OUT)
def opponent_names(snapshot, states=(PlayerStates.ACTIVE,)):
    """Names of the other players in one of the given states, in seat order."""
    me = snapshot["seat"]
    return [name for name, record in snapshot["players_data"].items()
            if record["position"] != me and record["state"] in states]

def needed_equity(snapshot, personality):
    opponents = count_opponents(snapshot)
    others = max(opponents - 1, 0)
    effective_pot = snapshot["pot_size"] + IMPLIED_CALLER_FACTOR * snapshot["to_call"] * others
    base = required_equity(snapshot["to_call"], effective_pot)
    extra = personality.tightness + CAUTION_SCALE * personality.multiway_caution * others
    bonus = POSITION_BONUS * position_value(snapshot)
    return min(1.0, max(0.0, base + extra - bonus))


def value_threshold(snapshot, personality):
    fair = 1 / (count_opponents(snapshot) + 1)
    return min(1.0, fair + VALUE_EDGE + personality.tightness)

def wanted_action(snapshot, equity, personality, rng):
    """What the bot would LIKE to do, before checking it is legal."""
    allowed = snapshot["legal_actions"]["action_list"]
    needed = needed_equity(snapshot, personality)
    strong = value_threshold(snapshot, personality)
    pushes = equity >= strong and rng.random() < personality.aggression
    if snapshot["to_call"] > 0:
        if equity < needed:
            return ActionType.FOLD
        return ActionType.RAISE if pushes else ActionType.CALL
    if pushes:
        return ActionType.BET if ActionType.BET in allowed else ActionType.RAISE
    return ActionType.CHECK


def clamp(value, low, high):
    return max(low, min(high, value))


def choose_action(snapshot, equity, personality, rng):
    legal = snapshot["legal_actions"]
    allowed = legal["action_list"]
    wanted = wanted_action(snapshot, equity, personality, rng)
    for option in FALLBACKS[wanted]:
        if option in allowed:
            chosen = option
            break
    else:
        raise ValueError(f"No legal action available: {allowed}")
    size = round(personality.bet_size * snapshot["pot_size"])
    if chosen == ActionType.BET:
        return Action(chosen, clamp(size, legal["min_bet"], legal["max_bet"]))
    if chosen == ActionType.RAISE:
        return Action(chosen, clamp(size, legal["min_raise"], legal["max_raise"]))
    return Action(chosen)