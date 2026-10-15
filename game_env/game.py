from actions import (
    discard_card,
    construct_card,
    construct_wonder
)

def apply_action(state, player_ID, action): 
    card = action["card_id"]
    if action["type"] == "discard_card": 
        discard_card(state, player_ID, card)
    if action["type"] == "construct_card": 
        construct_card(state, player_ID, card)
    if action["type"] == "construct_wonder": 
        construct_wonder(state, player_ID, card) 

def collect_coices(state, player_ID, action, legal_actions):
    pass
