from copy import deepcopy 


def capture_snapshot(state, label, actions=None): 
    pending = state.pending_wonder_choice 

    snapshot = {
        "label": label, 
        "age": state.age, 
        "round_number": state.round_number, 
        "phase": state.phase, 
        "game_over": state.game_over, 
        "num_players": state.num_players, 
        "players": state.players,
        "discard_pile": state.discard_pile, 
        "pending_wonder_choice": (
            {
                "type": pending["type"],
                "player_id": pending["player_id"],
            }
            if pending else None 
        ), 
        "actions": actions or [],
    }

    return deepcopy(snapshot) 

