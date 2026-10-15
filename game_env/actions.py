from planning import(
    get_card_build_plans,
    get_RL_player_IDs,
    get_wonder_build_plans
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

        player["built"].append(hand.pop(i))
        return True

    raise ValueError(
        f"Card {card_ID} was not found in player {player_ID}'s hand"
    )

def construct_wonder(state, player_ID, card_ID, chosen_plan): 

    player = state.players[player_ID]
    hand = player["hand"]


    for i, card in enumerate(hand): 
        if card["id"] != card_ID:
            continue 

        R_player_ID, L_player_ID = get_RL_player_IDs(state, player_ID)

        player["coins"] -= sum(chosen_plan.values())
        state.players[R_player_ID]["coins"] += chosen_plan["right"]
        state.players[L_player_ID]["coins"] += chosen_plan["left"] 

        player["buried_cards"].append(hand.pop(i))
        player["completed_stages"] += 1
        return True
    raise ValueError(
        f"Card {card_ID} was not found in player {player_ID}'s hand"
    )