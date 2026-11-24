from .neighbours import get_RL_player_IDs
from .constants import COMMON_RESOURCES, RARE_RESOURCES

# A tag maps to (whose cards to count, colour, multiplier).

COIN_CARD_RULES = {
    "LRC_1coin_brown": ("all_three", "brown", 1),
    "LRC_2coin_grey": ("all_three", "grey", 2),
    "C_1coin_brown": ("self", "brown", 1),
    "C_2coin_grey": ("self", "grey", 2),
    "C_1coin_yellow": ("self", "yellow", 1),
    "C_3coin_red": ("self", "red", 3),
}

VP_CARD_RULES = {
    "LR_1VP_brown": ("neighbours", "brown", 1),
    "LR_2VP_grey": ("neighbours", "grey", 2),
    "LR_1VP_red": ("neighbours", "red", 1),
    "LR_1VP_yellow": ("neighbours", "yellow", 1),
    "LR_1VP_blue": ("neighbours", "blue", 1),
    "LR_1VP_green": ("neighbours", "green", 1),
    "LR_3VP_purple": ("neighbours", "purple", 3),
    "C_1VP_brown": ("self", "brown", 1),
    "C_2VP_grey": ("self", "grey", 2),
    "C_1VP_grey": ("self", "grey", 1),
    "C_1VP_red": ("self", "red", 1),
    "C_1VP_yellow": ("self", "yellow", 1),
   
    "C_1VP_purple": ("self", "purple", 1),
}
WONDER_EFFECTS = {
    "last_card_construct", 
    "discard_pile_construct", 
    "first_colour_card_free",
    "first_age_card_free", 
    "last_age_card_free",
}

DISCOUNTS = {
    "L_discount_common", 
    "R_discount_common", 
    "LR_discount_rare"}

KNOWN_SPECIAL_EFFECTS = (
    set(COIN_CARD_RULES) | set(VP_CARD_RULES) | WONDER_EFFECTS | DISCOUNTS
    | {"C_3coin_wonder", "C_1VP_wonders", "LRC_1VP_wonders",
       "C_7VP_wonders_complete"}
)


def get_completed_wonder_effects(player): 
    return{
        tag
        for stage in player["wonder"]["stages"][:player["completed_stages"]]
        for tag in stage["effects"].get("special", [])
    }

def count_cards(state, player_IDs, colours): 
    return sum(state.players[pid]["cards_colour"][colour]
               for pid in player_IDs for colour in colours) 

def _scope(state, player_ID, scope): 
    right, left = get_RL_player_IDs(state, player_ID)
    if scope == "self": 
        return (player_ID,)
    if scope == "neighbours": 
        return (left, right) 
    return (left, player_ID, right) 

def get_immediate_coin_gain(state, player_ID, source): 
    player = state.players[player_ID]
    effects = source["effects"]
    coins = effects.get("coins", 0)

    for tag in effects.get("special", []): 
        if tag in COIN_CARD_RULES: 
            scope, colour, multiplier = COIN_CARD_RULES[tag]
            coins += multiplier * count_cards(state, _scope(state, player_ID, scope), (colour,))

        elif tag == "C_3coin_wonder": 
            coins += 3 * player["completed_stages"] 

    return coins 

def apply_immediate_effects(state, player_ID, source): 
    player = state.players[player_ID]
    player["coins"] += get_immediate_coin_gain(state, player_ID, source)
    player["shields"] += source["effects"].get("shields", 0) 

def get_special_victory_points(state, player_ID, source): 
    player = state.players[player_ID]
    right, left = get_RL_player_IDs(state, player_ID)
    points = 0 

    for tag in source["effects"].get("special", []): 
        if tag in VP_CARD_RULES: 
            scope, colour, multiplier = VP_CARD_RULES[tag]
            points += multiplier * count_cards(state, _scope(state, player_ID, scope), (colour,))
        elif tag == "C_1VP_wonders": 
            points += player["completed_stages"] 
        elif tag == "LRC_1VP_wonders": 
            points += sum(state.players[pid]["completed_stages"] for pid in (left, player_ID, right))
        elif tag == "C_7VP_wonders_complete": 
            if player["completed_stages"] == len(player["wonder"]["stages"]): 
                points += 7
        
    return points 

def trade_discounts(effects): 
    tags = set(effects)
    discounts = {"L": {}, "R": {}}
    rare_prices, L_common_prices, R_common_prices = {}, {}, {}

    if "LR_discount_rare" in tags: 
        for side in discounts: 
            discounts[side].update(dict.fromkeys(RARE_RESOURCES, 1))
    for side in ("L", "R"):
        if f"{side}_discount_common" in tags: 
            discounts[side].update(dict.fromkeys(COMMON_RESOURCES, 1)) 

    return discounts 