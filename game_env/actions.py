"""Mechanics for already validated actions."""

from .neighbours import get_RL_player_IDs

def _find_index(cards, card_ID): 
    for index, card in enumerate(cards): 
        if card["id"] == card_ID: 
            return index 

def add_built_card(player, card): 
    player["built"].append(card)
    player["cards_colour"][card["colour"]] += 1

    return card 

def _pay(state, player_ID, plan): 
    right, left = get_RL_player_IDs(state, player_ID) 
    state.players[player_ID]["coins"] -= sum(plan.values()) 
    state.players[right]["coins"] += plan["right"]
    state.players[left]["coins"] += plan["left"] 

def discard_card(state, player_ID, card_ID): 
    player = state.players[player_ID]
    index = _find_index(player["hand"], card_ID) 

    state.discard_pile.append(player["hand"].pop(index))
    player["coins"] += 3

    return True 

def construct_card(state, player_ID, card_ID, chosen_plan): 
    player = state.players[player_ID]
    index = _find_index(player["hand"], card_ID) 

    _pay(state, player_ID, chosen_plan)

    return add_built_card(player, player["hand"].pop(index))

def construct_wonder(state, player_ID, card_ID, chosen_plan): 
    player = state.players[player_ID]
    index = _find_index(player["hand"], card_ID) 

    stage = player["wonder"]["stages"][player["completed_stages"]]
    _pay(state, player_ID, chosen_plan)
    player["buried_cards"].append(player["hand"].pop(index)) 
    player["completed_stages"] += 1

    return stage 

def construct_from_discard(state, player_ID, card_ID): 
    index = _find_index(state.discard_pile, card_ID) 

    return add_built_card(state.players[player_ID], state.discard_pile.pop(index))