from game_state import GameState
from itertools import product

def discard_card(state, player_ID, card_ID): 

    player = state.players[player_ID]
    hand = player["hand"]
    for i, card in enumerate(hand): 
        if card["id"] == card_ID:  
            state.discard_pile.append(hand.pop(i))
            player["coins"] += 3
            return True
    return False 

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

def get_RL_player_IDs(state, player_ID):
    num_players = len(state.players)
    right_ID = (player_ID + 1) % num_players
    left_ID = (player_ID - 1) % num_players
    return right_ID, left_ID  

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
        available = resources["fixed"].copy() 
        for resource in combination: 
            available[resource] = available.get(resource, 0) + 1
        yield available 

def get_missing_resources(cost, available):
    missing = {}
    for resource, required in cost.items(): 
        shortage = required - available.get(resource, 0) 
        if shortage > 0: 
            missing[resource] = shortage 

    return missing 

def get_purchase_allocations(missing, R_available, L_available): 
    buying_options = {}
    for resource, quantity in missing.items():
        splits = []
        for buy_right in range(quantity + 1): 
            buy_left = quantity - buy_right
            if (
                buy_right <= R_available.get(resource, 0) 
                and buy_left <= L_available.get(resource, 0)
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

def get_construction_plans(state, player_ID, card):
    player = state.players[player_ID]

    ### -- Card that cost coins -- ###
    cost_coins = card["cost"]["coins"]
    if cost_coins > 0:
        if cost_coins > player["coins"]: 
            return []
        
        return [{"bank": cost_coins, "left": 0, "right": 0}]

    ### -- Card that uses resources -- ###
    plans = []
    cost_resources = card["cost"]["resources"]
    if not cost_resources:
        return [{"bank": 0, "left": 0, "right": 0}]
    C_resources = get_player_resources(state, player_ID) 
    R_resources, L_resources = get_RL_resources(state, player_ID)

    # Calculate shortages for all combinations
    for available in production_options(C_resources): 
        missing = get_missing_resources(cost_resources, available)

        if not missing: # Player owns required resources
            candidate = {"bank": 0, "left": 0, "right": 0}
            if candidate not in plans: 
                plans.append(candidate) 

        else: 
            for R_available in production_options(R_resources):
                for L_available in production_options(L_resources):
                    for allocation in get_purchase_allocations(missing, R_available, L_available): 
                    
                        L_payment, R_payment = 0, 0
                        for split in allocation: 
                            R_payment += split["R"] * 2
                            L_payment += split["L"] * 2
                        if R_payment + L_payment > player["coins"]: 
                            continue 
                        candidate = {"bank": 0, "left": L_payment, "right": R_payment}
                        if candidate not in plans: 
                            plans.append(candidate) 
            
    return plans


def construct_card(state, player_ID, card_ID, chosen_plan):

    player = state.players[player_ID]
    hand = player["hand"]
    built_cards = player["built"]
    for i, card in enumerate(hand): 
        if card["id"] != card_ID: 
            continue

        free_chain = False
        # Checking duplicate cards 
        for built_card in built_cards: 
            if card["name"] == built_card["name"]:
                return False
            if card["name"] == built_card.get("chains_to", []):
                free_chain = True 
        if free_chain: 
            valid_plans = [{"bank": 0, "left": 0, "right": 0}]
        else: 
            valid_plans = get_construction_plans(state, player_ID, card)

        if chosen_plan not in valid_plans: 
            return False 

        R_player_ID, L_player_ID = get_RL_player_IDs

        player["coins"] -= sum(chosen_plan.values())
        state.players[R_player_ID]["coins"] += chosen_plan["right"]
        state.players[L_player_ID]["coins"] += chosen_plan["left"] 

        built_card.append(hand.pop(i))
        return True 
    return False