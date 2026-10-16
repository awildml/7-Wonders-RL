def get_RL_player_IDs(state, player_ID):
    num_players = len(state.players)
    right_ID = (player_ID + 1) % num_players
    left_ID = (player_ID - 1) % num_players
    return right_ID, left_ID  