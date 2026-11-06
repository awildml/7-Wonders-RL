from neighbours import get_RL_player_IDs

special_effects = {
    "L_discount_common",
    "R_discount_common",
    "LR_discount_rare",
    "LRC_1coin_brown",
    "LR_1VP_brown",
    "C_1VP_brown",
    "C_1coin_brown",
    "C_2coin_grey",
    "LR_2VP_grey",
    "C_2VP_grey",
    "C_1VP_grey",
    "C_1coin_yellow", 
    "C_1VP_yellow",
    "LR_1VP_yellow",
    "LR_1VP_blue",
    "LR_1VP_red",
    "LR_1VP_green",
    "C_1VP_purple",
    "LR_3VP_purple",
    "C_3coin_wonder", 
    "C_1VP_wonders",     
    "C_7VP_wonders_complete",
    "LRC_1VP_wonders",
    "LR_1VP_3coins"
}

wonder_effects = {
    "last_card_construct",
    "discard_pile_construct",
    "first_colour_card_free",
    "first_age_card_free",
    "last_age_card_free",
}

def get_completed_wonder_effects(player): 
    tags = set() 
    completed = player["completed_stages"] 

    for stage in player["wonder"]["stages"][:completed]: 
        tags.update(stage["effects"].get("special", []))

    return tags

def count_cards(state, player_IDs, colours): 
    total = 0

    for player_ID in player_IDs:
        player = state.players[player_ID]
        for colour in colours: 
            total += player["cards_colour"][colour]

    return total 

def get_special_victory_points(state, player_ID, source): 
    player = state.players[player_ID]
    effects = source["effects"] 
    points = 0 

    right_ID, left_ID = get_RL_player_IDs(state, player_ID) 

    for effect in effects.get("special", []): 
        if effect == "LR_1VP_brown": 
            points += count_cards(state, [right_ID, left_ID], ["brown"]) 
        elif effect == "LR_2VP_grey": 
            points += 2 * count_cards(state, [right_ID, left_ID], ["grey"]) 
        elif effect == "LR_1VP_red": 
            points += count_cards(state, [right_ID, left_ID], ["red"])  
        elif effect == "LR_1VP_yellow": 
            points += count_cards(state, [right_ID, left_ID], ["yellow"])          
        elif effect == "LR_1VP_blue": 
            points += count_cards(state, [right_ID, left_ID], ["blue"])  
        elif effect == "LR_1VP_green": 
            points += count_cards(state, [right_ID, left_ID], ["green"])  
        elif effect == "LR_3VP_purple": 
            points += 3 * count_cards(state, [right_ID, left_ID], ["purple"])
        
        elif effect == "C_1VP_brown": 
            points += player["cards_colour"]["brown"] 
        elif effect == "C_2VP_grey": 
            points += 2 * player["cards_colour"]["grey"]
        elif effect == "C_1VP_grey": 
            points += player["cards_colour"]["grey"]
        elif effect == "C_1VP_red":
            points += player["cards_colour"]["red"]
        elif effect == "C_1VP_yellow": 
            points += player["cards_colour"]["yellow"]         
        elif effect == "C_1VP_purple": 
            points += player["cards_colour"]["purple"] 

        elif effect == "C_1VP_wonders": 
            points += player["completed_stages"] 
        elif effect == "LRC_1VP_wonders": 
            points += player["completed_stages"] + state.players[right_ID]["completed_stages"] + state.players[left_ID]["completed_stages"] 
        elif effect == "C_7VP_wonders_complete": 
            if len(player["wonder"]["stages"]) == player["completed_stages"]: 
                points += 7 
        elif effect == "LR_1VP_3coins": 
            points += (state.players[left_ID]["coins"] + state.players[right_ID]["coins"]) // 3
            
        
    return points 

def get_immediate_coin_gain(state, player_ID, source): 
    player = state.players[player_ID]
    effects = source["effects"]

    coins = effects.get("coins", 0)
    right_ID, left_ID = get_RL_player_IDs(state, player_ID)

    for effect in effects.get("special", []): 
        if effect == "LRC_1coin_brown": 
            coins += count_cards(
                state, 
                [left_ID, player_ID, right_ID],
                ["brown"]
            )
        elif effect == "C_1coin_brown": 
            coins += player["cards_colour"]["brown"]
        elif effect == "C_2coin_grey":
            coins += 2 * player["cards_colour"]["grey"]
        elif effect == "C_3coin_wonder": 
            coins += 3 * player["completed_stages"]
        elif effect == "C_1coin_yellow": 
            coins += player["cards_colour"]["yellow"]
    return coins

def apply_immediate_effects(state, player_ID, source): 
    player = state.players[player_ID]
    player["coins"] += get_immediate_coin_gain(state, player_ID, source)
    player["shields"] += source["effects"].get("shields", 0) 

def trade_discounts(effects): 
    discounts = {"L": {}, "R": {}}
    rare_prices, L_common_prices, R_common_prices = {}, {}, {}

    if "LR_discount_rare" in effects: 
        rare_prices = {
            "glass": 1,
            "papyrus": 1,
            "cloth": 1
        }
    if "L_discount_common" in effects: 
        L_common_prices = {
            "wood": 1,
            "stone": 1,
            "ore": 1,
            "clay": 1
        }
    if "R_discount_common" in effects: 
            R_common_prices = {
                "wood": 1,
                "stone": 1,
                "ore": 1,
                "clay": 1
            }

    discounts["L"].update(rare_prices)
    discounts["L"].update(L_common_prices)
    discounts["R"].update(rare_prices)
    discounts["R"].update(R_common_prices)

    return discounts