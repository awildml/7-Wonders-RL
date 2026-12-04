from itertools import product

from .constants import DISCARD_BUILD, LAST_CARD, NORMAL, RESOURCES, free_payment
from .effects import get_completed_wonder_effects, trade_discounts
from .neighbours import get_RL_player_IDs, valid_player_ID

def collect_resources(wonder, built_cards, completed_stages, trade_only=False):
    resources = {"fixed": wonder["starting_production"].copy(), "choices":[]}
    sources = [card for card in built_cards
               if not trade_only or card["colour"] in ("brown", "grey")]

    if not trade_only:
        sources += wonder["stages"][:completed_stages] 

    for source in sources: 
        production = source["effects"].get("production") 
        if production is None: 
            continue 

        if production["type"] == "fixed":
            for resource, amount in production["resources"].items():
                resources["fixed"][resource] = (
                    resources["fixed"].get(resource, 0) + amount 
                )
        elif production["type"] == "choose_public" or not trade_only:
            resources["choices"].append(production["resources"].copy())

    return resources

def get_player_resources(state, player_ID, trade_only=False):
    """
    Returns example: resources = {"fixed": {"wood: 1, "stone": 2}, "choices": [{"wood": 1, "stone": 1}]
    """
    player = state.players[player_ID]
    return collect_resources(player["wonder"], player["built"], player["completed_stages"], trade_only)

def get_RL_resources(state, player_ID): 
    right, left = get_RL_player_IDs(state, player_ID) 
    return (get_player_resources(state, right, trade_only=True),
            get_player_resources(state, left, trade_only=True))

def production_options(resources, needed=None): 

    def capped(amount, resource): 
        return min(amount, needed.get(resource, 0)) if needed is not None else amount 

    states = {tuple(capped(resources["fixed"].get(r, 0), r) for r in RESOURCES)}
    for options in resources["choices"]: 
        next_states = set()
        for counts in states:
            for resource, amount in options.items(): 
                candidate = list(counts)
                index = RESOURCES.index(resource) 
                candidate[index] = capped(candidate[index] + amount, resource) 
                next_states.add(tuple(candidate)) 

        states = next_states
    for counts in sorted(states): 
        yield {r: amount for r, amount in zip(RESOURCES, counts) if amount}   

def get_missing_resources(cost, available):
    return {resource: required - available.get(resource, 0)
            for resource, required in cost.items() 
            if required > available.get(resource, 0)}

def get_purchase_allocations(missing, R_available, L_available): 
    options = []
    for resource, quantity in missing.items():
        minimum_right = max(0, quantity - L_available.get(resource, 0)) 
        maximum_right = min(quantity, R_available.get(resource, 0))

        if minimum_right > maximum_right: 
            return 

        options.append([
            {"resource": resource, "R": right, "L": quantity - right}
            for right in range(minimum_right, maximum_right + 1)
        ])

    yield from product(*options)

def get_player_trade_prices(state, player_ID):
    player = state.players[player_ID]
    tags = [tag for card in player["built"] for tag in card["effects"].get("special", [])]
    tags += list(get_completed_wonder_effects(player))

    return trade_discounts(tags) 

def get_construction_plans(state, player_ID, source):
    player = state.players[player_ID]
    bank = source["cost"]["coins"]
    budget = player["coins"] - bank

    if budget < 0: 
        return [] 
    cost = source["cost"]["resources"]
    if not cost: 
        return [{"bank": bank, "left": 0, "right": 0}]

    own = get_player_resources(state, player_ID) 
    right_resources, left_resources = get_RL_resources(state, player_ID) 
    prices = get_player_trade_prices(state, player_ID)
    plans = set() 
    seen_shortages = set() 

    for available in production_options(own, cost): 
        missing = get_missing_resources(cost, available)
        signature = tuple(sorted(missing.items()))

        if signature in seen_shortages: 
            continue
        seen_shortages.add(signature)

        if not missing:
            plans.add((bank, 0, 0))
            continue 

        right_options = tuple(production_options(right_resources, missing)) 
        left_options = tuple(production_options(left_resources, missing))

        for right in right_options: 
            for left in left_options: 
                for allocation in get_purchase_allocations(missing, right, left): 
                    right_payment = sum(s["R"] * prices["R"].get(s["resource"], 2) for s in allocation)
                    left_payment = sum(s["L"] * prices["L"].get(s["resource"], 2) for s in allocation)

                    if left_payment + right_payment <= budget: 
                        plans.add((bank, left_payment, right_payment))

    return [{"bank": b, "left": left, "right": right} for b, left, right in sorted(plans)]

def get_card_build_plans(state, player_ID, card_ID): 
    player = state.players[player_ID]
    card = next((card for card in player["hand"] if card["id"] == card_ID), None)

    if card is None or any(c["name"] == card["name"] for c in player["built"]):
        return []

    free_chain = any(card["name"] in c.get("chains_to", []) for c in player["built"]) 
    tags = get_completed_wonder_effects(player) 

    first_colour = ("first_colour_card_free" in tags
                    and not any(c["colour"] == card["colour"] for c in player["built"]))
    normal_turn = state.phase == NORMAL
    first_round = normal_turn and state.round_number == 1 and "first_age_card_free" in tags
    last_round = normal_turn and state.round_number == 6 and "last_age_card_free" in tags

    if free_chain or first_colour or first_round or last_round: 
        return [free_payment()]

    return get_construction_plans(state, player_ID, card) 

def get_wonder_build_plans(state, player_ID, card_ID): 

    player = state.players[player_ID]
    if not any(card["id"] == card_ID for card in player["hand"]): 
        return []

    stage = player["completed_stages"]
    if stage >= len(player["wonder"]["stages"]): 
        return [] 
    return get_construction_plans(state, player_ID, player["wonder"]["stages"][stage])

def get_discard_build_actions(state, player_ID): 
    if not valid_player_ID(state, player_ID): 
        return []

    built_names = {card["name"] for card in state.players[player_ID]["built"]}
    return [
            {
            "type": "construct_from_discard", 
            "card_id": card["id"], 
            "payment": free_payment()
            } 
            for card in state.discard_pile if card["name"] not in built_names
            ]
    
def get_legal_actions(state, player_ID): 

    if state.game_over or not valid_player_ID(state, player_ID):
        return []
    if state.phase in (DISCARD_BUILD, LAST_CARD): 
        if state.pending_wonder_choice["player_id"] != player_ID: 
            return [] 
        if state.phase == DISCARD_BUILD: 
            return get_discard_build_actions(state, player_ID) 

    elif state.phase != NORMAL or player_ID in state.pending_actions: 
        return [] 

    actions = [] 
    for card in state.players[player_ID]["hand"]: 
        for kind, planner in (("construct_card", get_card_build_plans),
                              ("construct_wonder", get_wonder_build_plans)): 
            for plan in planner(state, player_ID, card["id"]): 
                actions.append({"type": kind, 
                                "card_id": card["id"],
                                "payment": plan})
        actions.append({"type": "discard_card", 
                        "card_id": card["id"], 
                        "payment": free_payment()})

    return actions