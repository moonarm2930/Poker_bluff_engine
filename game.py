from evaluator import best_hand, describe_hand

def _emit(on_event, kind, data):
    if on_event is not None:
        on_event(kind, data)


def play_betting_round(engine, on_event=None):
    i = 0
    while engine.players_to_act:
        i += 1
        if i > 500:
            raise RuntimeError("Betting round did not finish")
        p = engine.players_to_act[0]
        snapshot = engine.build_snapshot(p)
        action = p.get_action(snapshot)
        entry = engine.apply_action(p, action)
        _emit(on_event, "action", entry)
        if engine.is_hand_over_early():
            break


def betting_possible(engine):
    return len(engine.players_to_act) >= 2


def play_street(engine, street_name, n_cards, on_event=None):
    engine.street = street_name
    engine.deal_community(n_cards)
    _emit(on_event, "street", {
        "street": street_name,
        "cards": list(engine.community_cards),
    })
    engine.start_betting_round()
    if betting_possible(engine):
        play_betting_round(engine, on_event)


def showdown(engine):
    players = engine.players_in_hand()
    if not players:
        return []
    scores = {p: best_hand(p.hand + engine.community_cards) for p in players}
    top = max(scores.values())
    return [p for p in players if scores[p] == top]

def resolve_hand(engine):
    if engine.is_hand_over_early():
        winners = engine.players_in_hand()
        showdown_happened = False
    else:
        winners = showdown(engine)
        showdown_happened = True
    payouts = engine.award_pot(winners)
    return {"winners": winners, "payouts": payouts, "showdown": showdown_happened}


def play_hand(engine, on_event=None):
    engine.start_hand()
    _emit(on_event, "hand_start", {
        "dealer": engine.players[engine.dealer_position].name,
        "small_blind": engine.players[engine.small_blind_position].name,
        "big_blind": engine.players[engine.big_blind_position].name,
    })
    play_betting_round(engine, on_event)
    for street_name, card_count in [("flop", 3), ("turn", 1), ("river", 1)]:
        if engine.is_hand_over_early():
            break
        play_street(engine, street_name, card_count, on_event)
    result = resolve_hand(engine)
    data = {
        "winners": [p.name for p in result["winners"]],
        "payouts": dict(result["payouts"]),
        "showdown": result["showdown"],
    }
    if result["showdown"]:
        revealed = engine.players_in_hand()
        data["hands"] = {p.name: list(p.hand) for p in revealed}
        data["hand_names"] = {
            p.name: describe_hand(best_hand(p.hand + engine.community_cards))
            for p in revealed
        }
    _emit(on_event, "hand_over", data)
    engine.finish_hand()
    return result


def play_session(engine, hands, on_event=None):
    results = []
    for _ in range(hands):
        if len([p for p in engine.players if p.chips > 0]) < 2:
            break
        results.append(play_hand(engine, on_event))
    return results
