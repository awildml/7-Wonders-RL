from actions import (
    discard_card,
    construct_card,
    construct_wonder,
    construct_from_discard
)
from planning import (
    get_legal_actions,
    get_RL_player_IDs,
    get_discard_build_actions
)
from effects import (
    apply_immediate_effects,
    get_completed_wonder_effects)

from deal_cards import Deal_Cards

def get_wonder_choice_actions(state, player_ID): 
    pending = state.pending_wonder_choice 

    if pending is None or pending["player_id"] != player_ID: 
        return [] 

def apply_action(state, player_ID, action): 
    """
    Helper for applying the selected action 
    """
    card = action["card_id"]
    if action["type"] == "discard_card": 
        discard_card(state, player_ID, card)
        return None 
    elif action["type"] == "construct_card": 
        return construct_card(state, player_ID, card, action["payment"])
    elif action["type"] == "construct_wonder": 
        return construct_wonder(state, player_ID, card, action["payment"]) 
    elif action["type"] == "construct_from_discard": 
        return construct_from_discard(state, player_ID, card)

def submit_action(state, player_ID, action):
    """
    Collect actions of players into one list. 
    """

    if player_ID in state.pending_actions: 
        return False 
    legal_actions = get_legal_actions(state, player_ID)
    if action not in legal_actions: 
        return False 
    state.pending_actions[player_ID] = action 
    return True     


def resolve_conflicts(state): 
    token_value = {"I": 1, "II": 3, "III": 5}
    win_token = token_value[state.age]
    
    for player_ID, player in enumerate(state.players): 
        right_ID, left_ID = get_RL_player_IDs(state, player_ID) 
        right_shields = state.players[right_ID]["shields"]
        left_shields = state.players[left_ID]["shields"]
        player_shields = player["shields"]

        if right_shields > player_shields: 
            player["defeat_tokens"] += 1
        elif right_shields < player_shields: 
            player["win_tokens"] += win_token

        if left_shields > player_shields: 
            player["defeat_tokens"] += 1
        elif left_shields < player_shields:
            player["win_tokens"] += win_token

    return True 

def resolve_age(state): 
    """
    Used for last round in an age: discard last cards, calculate war scores, 
    draws deck for new age and assign hands
    """

    resolve_conflicts(state)

    if state.age == "III": 
        state.game_over = True 
        return 
    if state.age == "I": 
        next_age = "II"
    elif state.age == "II": 
        next_age = "III"

    dealer = Deal_Cards(next_age, state.num_players) 
    dealer.shuffle_deck() 
    hands = dealer.deal_hands() 

    state.age = next_age
    state.round_number = 1

    for player_ID, player in enumerate(state.players): 
        player["hand"] = hands[player_ID]

def finish_normal_turn(state, new_sources): 
    for player_ID, source in new_sources: 
        apply_immediate_effects(state, player_ID, source) 

    if state.round_number == 6: 
        for player_ID, player in enumerate(state.players): 
            if (
                player["hand"] and 
                "last_card_construct" in get_completed_wonder_effects(player)
            ): 
                state.pending_wonder_choice = {
                    "type": "last_card_construct", 
                    "player_id": player_ID 
                }
                return 
            
        resolve_age(state)
        return
    step = -1 if state.age in ("I", "II") else 1 
    old_hands = [player["hand"] for player in state.players]

    for player_ID, hand in enumerate(old_hands):
        recipient_ID = (player_ID + step) % state.num_players
        state.players[recipient_ID]["hand"] = hand 

    state.round_number += 1

def resolve_round(state): 

    # Check unfinished actions or game over 
    if state.pending_wonder_choice is not None or state.game_over: 
        return False 

    pending_actions = state.pending_actions

    # Check if all players submitted actions 
    for player_ID in range(state.num_players): 
        if player_ID not in pending_actions:
            return False 
        
    new_sources = []
    for player_ID in range(state.num_players): 
        source = apply_action(state, player_ID, pending_actions[player_ID])

        if source is None: 
            continue 
        new_sources.append((player_ID, source))

        if (
            source["type"] == "construct_from_discard" and 
            "discard_pile_construct" in source["effects"].get("special", [])
            ): 
            discard_player_ID = player_ID 


    pending_actions.clear()

    if state.round_number == 6: 

        for player in state.players: 
            if "last_card_construct" not in get_completed_wonder_effects(player): 
                state.discard_pile.extend(player["hand"]) 
                player["hand"].clear() 

    if (
        discard_player_ID is not None and 
        get_discard_build_actions(state, discard_player_ID)
    ): 

        state.pending_wonder_choice = {
            "type": "discard_pile_construct", 
            "player_id": discard_player_ID,
            "new_sources": new_sources
        } 
        return True 

    finish_normal_turn(state, new_sources)
    return True 

