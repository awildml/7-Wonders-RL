from itertools import product
from effects import trade_discounts, get_completed_wonder_effects
from neighbours import get_RL_player_IDs

def collect_resources(wonder, built_cards, completed_stages, trade_only=False):
    resources = {
        "fixed": wonder["starting_production"].copy(), 
        "choices":[]
    }
    sources = [] 
    for card in built_cards: 
        if trade_only and card["colour"] not in ("brown", "grey"):
            continue
        sources.append(card)

    if not trade_only: 
        sources.extend(wonder["stages"][:completed_stages])

    for source in sources: 
        production = source["effects"].get("production") 
        if production is None: 
            continue 
        kind = production["type"]

        if kind == "fixed":
            for item, amount in production["resources"].items():
                resources["fixed"][item] = (
                    resources["fixed"].get(item, 0) + amount 
                )
        elif kind == "choose_public" or (kind == "choose_private" and not trade_only):
            resources["choices"].append(production["resources"].copy())

    return resources



def get_player_resources(state, player_ID, trade_only=False):
    """
    Returns example: resources = {"fixed": {"wood: 1, "stone": 2}, "choices": [{"wood": 1, "stone": 1}]
    """
    player = state.players[player_ID]
    return collect_resources(
        player["wonder"],
        player["built"],
        player["completed_stages"],
        trade_only=trade_only
    )

def get_RL_resources(state, player_ID): 
    R_player_ID, L_player_ID = get_RL_player_IDs(state, player_ID) 
    return (
        get_player_resources(state, R_player_ID, trade_only=True),
        get_player_resources(state, L_player_ID, trade_only=True)
    )

def production_options(resources): 
    for combination in product(*resources["choices"]):
        avail = resources["fixed"].copy() 
        for resource in combination: 
            avail[resource] = avail.get(resource, 0) + 1
        yield avail 

def get_missing_resources(cost, avail):
    missing = {}
    for resource, required in cost.items(): 
        shortage = required - avail.get(resource, 0) 
        if shortage > 0: 
            missing[resource] = shortage 

    return missing 

def get_purchase_allocations(missing, R_avail, L_avail): 
    buying_options = {}
    for resource, quantity in missing.items():
        splits = []
        for buy_right in range(quantity + 1): 
            buy_left = quantity - buy_right
            if (
                buy_right <= R_avail.get(resource, 0) 
                and buy_left <= L_avail.get(resource, 0)
            ): 
                splits.append({
                    "resource": resource,
                    "R": buy_right,
                    "L": buy_left
                })

        if not splits: 
            return 

        buying_options[resource] = splits 

    yield from product(*buying_options.values())

def get_player_trade_prices(state, player_ID):
    effects = []

    for card in state.players[player_ID]["built"]:
        if card["colour"] == "yellow":
            effects.extend(card["effects"].get("special", []))

    return trade_discounts(effects)

def get_discard_build_actions(state, player_ID): 
    player = state.players[player_ID] 
    built_names = {card["name"] for card in player["built"]}

    return [
        {
            "type": "construct_from_discard",
            "card_id": card["id"], 
            "payment": {"bank": 0, "left": 0, "right": 0}
        }
        for card in state.discard_pile
        if card["name"] not in built_names 
    ]

# TODO: apply the effects of trade discount yellow cards when getting a construction plan
def get_construction_plans(state, player_ID, card):
    player = state.players[player_ID]

    ### -- Card that cost coins -- ###
    cost_coins = card["cost"]["coins"]
    if cost_coins > 0:
        if cost_coins > player["coins"]: 
            return []
        
        return [{"bank": cost_coins, "left": 0, "right": 0}]

    ### -- Card that uses resources -- ###
    plans = []#
    prices = get_player_trade_prices(state, player_ID)
    cost_resources = card["cost"]["resources"]
    if not cost_resources:
        return [{"bank": 0, "left": 0, "right": 0}]
    C_resources = get_player_resources(state, player_ID) 
    R_resources, L_resources = get_RL_resources(state, player_ID)

    # Calculate shortages for all combinations
    for avail in production_options(C_resources): 
        missing = get_missing_resources(cost_resources, avail)

        if not missing: # Player owns required resources
            candidate = {"bank": 0, "left": 0, "right": 0}
            if candidate not in plans: 
                plans.append(candidate) 

        else: 
            for R_avail in production_options(R_resources):
                for L_avail in production_options(L_resources):
                    for allocation in get_purchase_allocations(missing, R_avail, L_avail): 
                    
                        L_payment, R_payment = 0, 0
                        for split in allocation:
                            resource = split["resource"] 
                            R_payment += split["R"] * prices["R"].get(resource, 2)
                            L_payment += split["L"] * prices["L"].get(resource, 2) 
                        if R_payment + L_payment > player["coins"]: 
                            continue 
                        candidate = {"bank": 0, "left": L_payment, "right": R_payment}
                        if candidate not in plans: 
                            plans.append(candidate) 
            
    return plans

def get_card_build_plans(state, player_ID, card_ID): 
    player = state.players[player_ID]
    hand = player["hand"]
    built_cards = player["built"]
    for card in hand: 
        if card["id"] != card_ID: 
            continue

        free_chain = False
        has_built_colour = False 
        # Checking duplicate cards 
        for built_card in built_cards: 
            if card["name"] == built_card["name"]:
                return []
            if card["name"] in built_card.get("chains_to", []):
                free_chain = True 
            if card["colour"] == built_card["colour"]: 
                has_built_colour = True 

        tags = get_completed_wonder_effects(player) 

        first_colour_free = (
            "first_colour_card_free" in tags and not has_built_colour
        )
        first_round_free = (
            "first_age_card_free" in tags and state.round_number == 1
        )
        last_round_free = (
            "last_age_card_free" in tags and state.round_number == 6 
        )
        
        if free_chain or first_colour_free or first_round_free or last_round_free: 
            return [{"bank": 0, "left": 0, "right": 0}]
        
        return get_construction_plans(state, player_ID, card)
    return []

def get_wonder_build_plans(state, player_ID, card_ID): 

    player = state.players[player_ID]
    hand = player["hand"]
    cur_stage = player["completed_stages"]
    max_stages = len(player["wonder"]["stages"])
    if cur_stage >= max_stages: 
        return []  
    next_stage = player["wonder"]["stages"][cur_stage]

    for card in hand: 
        if card["id"] != card_ID:
            continue 
        return get_construction_plans(state, player_ID, next_stage)

    return []

def get_legal_actions(state, player_ID): 
    player = state.players[player_ID]
    hand = player["hand"]
    legal_actions = []
    for card in hand: 
        build_plans = get_card_build_plans(state, player_ID, card["id"]) 
        for plan in build_plans: 
            action = {
                "type": "construct_card",
                "card_id": card["id"],
                "payment": plan
            }
            legal_actions.append(action)
        wonder_plans = get_wonder_build_plans(state, player_ID, card["id"])
        for plan in wonder_plans: 
            action = {
                "type": "construct_wonder",
                "card_id": card["id"],
                "payment": plan 
            } 
            legal_actions.append(action)
        legal_actions.append({
            "type": "discard_card",
            "card_id": card["id"],
            "payment": {"bank": 0, "left": 0, "right": 0}
        })

    return legal_actions 