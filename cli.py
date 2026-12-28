from action import ActionType
from evaluator import best_hand, describe_hand
from player import PlayerStates


def reveal_rows(players, board):
    """(name, cards, folded, hand name) for everyone who was dealt cards this hand."""
    rows = []
    for p in players:
        if not p.hand:
            continue                                   # not dealt in: no chips
        text = describe_hand(best_hand(p.hand + list(board))) if len(board) >= 3 else None
        rows.append((p.name, p.hand, p.state == PlayerStates.OUT, text))
    return rows


def format_all_hands(rows):
    name_width = max(len(r[0]) for r in rows)
    cards_width = max(len(format_cards(r[1])) for r in rows)
    lines = ["--- Other hands ---"]
    for name, cards, folded, text in rows:
        notes = ", ".join(part for part in (text, "folded" if folded else "") if part)
        lines.append(f"{name:<{name_width}}  {format_cards(cards):<{cards_width}}  {notes}".rstrip())
    return "\n".join(lines)

def format_cards(cards):
    if not cards:
        return "--"
    return " ".join(str(c) for c in cards)
def format_action(entry):
    name = entry["player"]
    kind = entry["action"].name
    to = entry["bet_to"]
    if kind == "FOLD":
        return f"{name} folds"
    if kind == "CHECK":
        return f"{name} checks"
    if kind == "CALL":
        return f"{name} calls ({to})" if entry["chips_committed"] else f"{name} checks"
    if kind == "BET":
        return f"{name} bets {to}"
    if kind == "RAISE":
        return f"{name} raises to {to}"
    if kind == "ALL_IN":
        return f"{name} is all-in for {to}"
    raise ValueError(f"Unknown action: {kind}")
STATE_LABELS = {"ACTIVE": "", "ALL_IN": "all-in", "OUT": "out"}
def format_table(snapshot):
    lines = [
        f"=== {snapshot['street'].upper()} ===",
        f"Board : {format_cards(snapshot['community_cards'])}",
        f"Pot   : {snapshot['pot_size']}",
        f"Your hand: {format_cards(snapshot['hand'])}",
        "-" * 60,
    ]
    records = sorted(snapshot["players_data"].values(), key=lambda r: r["position"])
    for rec in records:
        seat = rec["position"]
        markers = []
        if seat == snapshot["dealer_position"]:
            markers.append("D")
        if seat == snapshot["small_blind_position"]:
            markers.append("SB")
        if seat == snapshot["big_blind_position"]:
            markers.append("BB")
        tag = "* " if seat == snapshot["seat"] else "  "
        label = f"{rec['name']} ({','.join(markers)})" if markers else rec["name"]
        state = STATE_LABELS[rec["state"].name]
        lines.append(f"{tag}{seat:<3} {label:<18} {rec['chips']:>8} {rec['current_bet']:>6}  {state}")
    return "\n".join(lines)
def format_options(snapshot):
    legal = snapshot["legal_actions"]
    allowed = legal["action_list"]
    highest = snapshot["highest_bet"]
    parts = []
    if ActionType.FOLD in allowed:
        parts.append("(f)old")
    if ActionType.CHECK in allowed:
        parts.append("chec(k)")
    if ActionType.CALL in allowed:
        parts.append(f"(c)all {legal['to_call']}")
    if ActionType.BET in allowed:
        parts.append(f"(b)et {legal['min_bet']}-{legal['max_bet']}")
    if ActionType.RAISE in allowed:
        parts.append(f"(r)aise to {highest + legal['min_raise']}-{highest + legal['max_raise']}")
    if ActionType.ALL_IN in allowed:
        parts.append("(a)ll-in")
    return "  ".join(parts)


def format_result(result):
    winners = ", ".join(f"{n} wins {amt}" for n, amt in result["payouts"].items())
    return winners + (" at showdown" if result["showdown"] else " (everyone folded)")
def format_showdown(data):
    hands = data["hands"]
    name_width = max(len(name) for name in hands)
    cards_width = max(len(format_cards(cards)) for cards in hands.values())
    lines = ["--- Showdown ---"]
    for name, cards in hands.items():
        marker = "  <- wins" if name in data["winners"] else ""
        lines.append(
            f"{name:<{name_width}}  {format_cards(cards):<{cards_width}}  "
            f"{data['hand_names'][name]}{marker}"
        )
    return "\n".join(lines)
def print_event(kind, data):
    if kind == "hand_start":
        print(f"\nNew hand. Dealer: {data['dealer']}, SB: {data['small_blind']}, BB: {data['big_blind']}")
    elif kind == "action":
        print(format_action(data))
    elif kind == "street":
        print(f"\n--- {data['street'].upper()}: {format_cards(data['cards'])} ---")
    elif kind == "hand_over":
        if "hands" in data:
            print(format_showdown(data))
        print(format_result(data))
def format_explanation(bot):
    """One line saying why a bot did what it just did (a debugging and demo aid)."""
    reason = getattr(bot, "last_reason", "") or "no reason recorded"
    equity = getattr(bot, "last_equity", None)
    if equity is None:
        return f"      [{bot.name}: {reason}]"
    return f"      [{bot.name}: {reason}; thinks it wins {equity:.0%}]"


def make_printer(hero, explain=None, reveal=None):
    board = []
    def printer(kind, data):
        print_event(kind, data)
        if kind == "hand_start":
            board.clear()
            print(f"Your cards: {format_cards(hero.hand)}")
        elif kind == "street":
            board[:] = data["cards"]
        elif kind == "action" and explain and data["player"] in explain:
            print(format_explanation(explain[data["player"]]))
        elif kind == "hand_over" and reveal:
            rows = [r for r in reveal_rows(reveal, board) if r[2] or not data["showdown"]]
            if rows:
                print(format_all_hands(rows))
    return printer