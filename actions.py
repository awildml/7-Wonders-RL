from game_state import GameState

def discard_card(state, player_ID, card_ID): 

    player = state.players[player_ID]
    hand = player["hand"]
    for i, card in enumerate(hand): 
        if card["id"] == card_ID:  
            state.discard_pile.append(hand.pop(i))
            player["coins"] += 3
            return True
    return False 

def get_C_resources(state, player_ID):
    player = state.players[player_ID]
    built_cards = player["built"]
    resources = {"fixed":{}, "choices":[]}
    for card in built_cards:
        if "production" in card["effects"]:
            production = card["effects"]["production"]
            if production["type"] == "fixed": 
                for item, amount in production["resources"].items(): 
                    resources["fixed"][item] = (
                        resources["fixed"].get(item, 0) + amount
                    )
            elif production["type"] in ("choose_private", "choose_public"): 
                resources["choices"].append(production["resources"].copy())
    return resources

# def construct_card(state, player_ID, card_ID):

#     player = state.players[player_ID]
#     hand = player["hand"]
#     for i, card in enumerate(hand): 
#         if card["id"] == card_ID: 
            
