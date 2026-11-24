from copy import deepcopy

from .neighbours import valid_player_ID
from .planning import get_legal_actions


def get_observation(state, player_ID):
    if not valid_player_ID(state, player_ID):
        raise ValueError(f"Invalid player ID: {player_ID}")
    boards = []
    for player in state.players:
        boards.append({
            "id": player["id"], "coins": player["coins"], "built": deepcopy(player["built"]),
            "wonder": deepcopy(player["wonder"]), "completed_stages": player["completed_stages"],
            "hand_size": len(player["hand"]), "shields": player["shields"],
            "win_tokens": player["win_tokens"], "defeat_tokens": player["defeat_tokens"],
            "cards_colour": player["cards_colour"].copy(),
        })
    active = state.pending_wonder_choice
    discard_visible = state.phase == "discard_build" and active["player_id"] == player_ID
    return {
        "player_id": player_ID, "age": state.age, "round_number": state.round_number,
        "phase": state.phase, "game_over": state.game_over, "players": boards,
        "hand": deepcopy(state.players[player_ID]["hand"]),
        "discard_count": len(state.discard_pile),
        "discard_options": deepcopy(state.discard_pile) if discard_visible else [],
        "active_wonder_player": active["player_id"] if active else None,
        "legal_actions": deepcopy(get_legal_actions(state, player_ID)),
    }
