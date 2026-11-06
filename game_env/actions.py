from planning import(
    get_RL_player_IDs
)

def discard_card(state, player_ID, card_ID): 

    player = state.players[player_ID]
    hand = player["hand"]
    for i, card in enumerate(hand): 
        if card["id"] == card_ID:  
            state.discard_pile.append(hand.pop(i))
            player["coins"] += 3
            return True
    return False 

def construct_card(state, player_ID, card_ID, chosen_plan):

    player = state.players[player_ID]
    hand = player["hand"]

    for i, card in enumerate(hand):
        if card["id"] != card_ID:
            continue

        R_player_ID, L_player_ID = get_RL_player_IDs(
            state, player_ID
        )

        player["coins"] -= sum(chosen_plan.values())
        state.players[R_player_ID]["coins"] += chosen_plan["right"]
        state.players[L_player_ID]["coins"] += chosen_plan["left"]

        constructed_card = hand.pop(i) 
        player["built"].append(constructed_card)
        player["cards_colour"][constructed_card["colour"]] += 1
        return constructed_card

    raise ValueError(
        f"Card {card_ID} was not found in player {player_ID}'s hand"
    )

def construct_wonder(state, player_ID, card_ID, chosen_plan): 

    player = state.players[player_ID]
    hand = player["hand"]
    wonder = player["wonder"]

    for i, card in enumerate(hand): 
        if card["id"] != card_ID:
            continue 

        R_player_ID, L_player_ID = get_RL_player_IDs(state, player_ID)

        player["coins"] -= sum(chosen_plan.values())
        state.players[R_player_ID]["coins"] += chosen_plan["right"]
        state.players[L_player_ID]["coins"] += chosen_plan["left"] 

        completed_stage = wonder["stages"][player["completed_stages"]]
        player["buried_cards"].append(hand.pop(i))
        player["completed_stages"] += 1
        return completed_stage
    
    raise ValueError(
        f"Card {card_ID} was not found in player {player_ID}'s hand"
    )

def construct_from_discard(state, player_ID, card_ID): 
    player = state.players[player_ID]
    discard_pile = state.discard_pile
    for i, card in enumerate(discard_pile): 
        if card["id"] != card_ID: 
            continue 
        constructed_card = discard_pile.pop(i) 
        player["built"].append(constructed_card)
        player["cards_colour"][constructed_card["colour"]] += 1
    return constructed_card