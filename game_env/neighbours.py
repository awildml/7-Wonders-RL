def valid_player_ID(state, player_ID): 
    return type(player_ID) is int and 0 <= player_ID < state.num_players

def get_RL_player_IDs(state, player_ID):
    return ((player_ID + 1) % state.num_players, 
            (player_ID - 1) % state.num_players) 