""" Three-player game test with random selection agents. 

"""

import json 
import random 
from pathlib import Path 

from deal_cards import Deal_Cards
from game_state import GameState
from planning import get_legal_actions
from game import submit_action, resolve_round 
from scoring import score 

def create_test_state(): 
    path = Path(__file__).with_name("wonders.json") 
    with path.open(encoding="utf-8") as file: 
        definitions = json.load(file) 

    assigned_wonders = [
        definitions["Alexandria"]["A"],
        definitions["Ephesos"]["A"],
        definitions["Gizah"]["A"]
    ]

    dealer = Deal_Cards("I", 3)
    dealer.shuffle_deck() 
    hands = dealer.deal_hands() 

    return GameState(num_players=3, hands=hands, assigned_wonders=assigned_wonders) 

def play_random_round(state): 
    for player_ID in range(state.num_players): 
        legal_actions = get_legal_actions(state, player_ID) 

        assert legal_actions, (
            f"Player {player_ID} has no legal actions"
        )

        action = random.choice(legal_actions)
        accepted = submit_action(state, player_ID, action) 

        assert accepted, (
           f"Player {player_ID}'s action was rejected: {action}"
        )

        print(f" Player {player_ID}: {action}")

    resolved = resolve_round(state) 

    assert resolved, "Round did not resolve"

    assert not state.pending_actions, ("Pending actions were not cleared") 

def run_test_game(): 
    random.seed(42) 
    state = create_test_state() 
    rounds_played = 0 

    while not state.game_over: 
        assert rounds_played < 18, ("Thegame did not finish after 18 normal rounds")

        print(f"\nAge {state.age}, round {state.round_number}")

        play_random_round(state) 
        rounds_played += 1

        for player in state.players: 
            assert player["coins"] >= 0, (f"Player {player['id']} has negative coins")

            print(
                f"  Player {player['id']}: "
                f"{player['coins']} coins, "
                f"{len(player['built'])} cards built, "
                f"{player['completed_stages']} stages completed"
            )

    if not state.game_over and state.round_number == 1: 
        assert all(
            len(player["hand"]) == 7
            for player in state.players 
        ), "A new age did not deal 7 cards to each player"
    assert rounds_played == 18 
    assert state.age == "III"
    assert all(not player["hand"] for player in state.players)

    print("\nGame finished successfully.")

    if state.game_over: 
        for player in state.players: 
            scores, score_total = score(state, player["id"])
            print(
                f" Player {player["id"]}: {score_total} VP\n"
                f"Breakdown: {scores}"
            )


if __name__ == "__main__": 
    run_test_game() 
