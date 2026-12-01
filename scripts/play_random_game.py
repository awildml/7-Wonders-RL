"""Play and print a three-player game using uniformly random legal actions.

py -m scripts.play_random_game --wonders Halikarnassos:B Babylon:B Olympia:B --seed 0

Requires the controller and dependency corrections from the code review.
"""

import argparse
import random
import json 
from pathlib import Path 

from game_env.constants import DISCARD_BUILD, LAST_CARD, NORMAL
from game_env.data import load_wonders
from game_env.game import (
    create_game,
    get_wonder_choice_actions,
    resolve_round,
    submit_action,
    submit_wonder_choice,
)
from game_env.neighbours import get_RL_player_IDs
from game_env.planning import get_legal_actions
from game_env.scoring import score
from game_env.recording import capture_snapshot


DEFAULT_WONDERS = ("Alexandria:A", "Ephesos:A", "Gizah:A")


def choose_random_action(legal_actions, rng):
    """The random policy needs only the available actions."""
    if not legal_actions:
        raise RuntimeError("The active player has no legal actions.")
    return rng.choice(legal_actions)


def describe_action(state, player_ID, action):
    """Describe a choice before resolution moves its card out of its source."""
    player = state.players[player_ID]
    kind = action["type"]
    source = state.discard_pile if kind == "construct_from_discard" else player["hand"]
    card = next(card for card in source if card["id"] == action["card_id"])
    label = card["name"]

    if kind == "discard_card":
        return f"DISCARD {label}\nGain: 3 coins"
    if kind == "construct_from_discard":
        return f"BUILD {label}\nCost: free"

    if kind == "construct_card":
        description = f"BUILD {label}"
    elif kind == "construct_wonder":
        description = f"WONDER using {label}"
    else:
        raise ValueError(f"Unknown action type: {kind}")

    right, left = get_RL_player_IDs(state, player_ID)
    payment = action["payment"]
    if not sum(payment.values()):
        return f"{description}\nCost: free"

    parts = []

    if payment["bank"]: 
        parts.append(f"bank({payment['bank']})")
    if payment["left"]: 
        parts.append(f"L/P{left}({payment['left']})")
    if payment["right"]:
        parts.append(f"R/P{right}({payment['right']})")

    cost =", ".join(parts) if parts else "free"
    return f"{description}\nCost: {cost}"


def print_player_status(state):
    for player in state.players:
        military = player["win_tokens"] - player["defeat_tokens"]
        print(
            f"  Player {player['id']}: {player['coins']} coins, "
            f"{len(player['built'])} built cards, "
            f"{player['completed_stages']} Wonder stages, "
            f"{player['shields']} shields, {military} military VP"
        )


def run_game(wonder_selection, seed=42):
    state = create_game(3, seed=seed, wonder_selection=wonder_selection)

    history = [
        capture_snapshot(state, "Initial position")
    ]
    # Keep policy sampling separate from the engine's shuffle/dealing generator.
    agent_rng = random.Random(seed)
    normal_rounds = 0
    extra_choices = 0

    print(f"Three-player random game | seed {seed}")
    for player in state.players:
        print(f"  Player {player['id']}: {player['wonder']['name']}")

    while not state.game_over:
        if state.phase != NORMAL or normal_rounds >= 18:
            raise RuntimeError("Unexpected phase or too many normal rounds.")

        age, round_number = state.age, state.round_number
        print(f"\nAge {age}, round {round_number}")

        round_actions = [] 

        # Player action loop 
        for player_ID in range(3):
            action = choose_random_action(get_legal_actions(state, player_ID), agent_rng)
            description = describe_action(state, player_ID, action)
            if not submit_action(state, player_ID, action):
                raise RuntimeError(f"Player {player_ID}'s normal action was rejected: {action}")
            print(f"  Player {player_ID} selected: {description}")

            # Record for history 
            round_actions.append({
                "player_id": player_ID, 
                "action": action, 
                "description": description
            })

        if not resolve_round(state):
            raise RuntimeError("The controller rejected a fully submitted round.")
        normal_rounds += 1

        history.append(capture_snapshot(
            state, f"Previous: Age {age}, round {round_number}: normal actions", 
            round_actions 
        ))

        # Special wonder choices 
        while state.pending_wonder_choice is not None:
            if extra_choices >= 100:
                raise RuntimeError("Extra Wonder decisions are not finishing.")
            player_ID = state.pending_wonder_choice["player_id"]
            if state.phase == DISCARD_BUILD:
                reason = "discard-pile Wonder ability"
            elif state.phase == LAST_CARD:
                reason = "last-card Wonder ability"
            else:
                raise RuntimeError(f"Unexpected Wonder-choice phase: {state.phase}")

            actions = get_wonder_choice_actions(state, player_ID)
            action = choose_random_action(actions, agent_rng)
            description = describe_action(state, player_ID, action)
            if not submit_wonder_choice(state, player_ID, action):
                raise RuntimeError(f"Player {player_ID}'s Wonder choice was rejected: {action}")
            extra_choices += 1
            print(f"  EXTRA - Player {player_ID} ({reason}): {description}")

            history.append(
                capture_snapshot(
                    state,
                    f"Previous: Age {age}, round {round_number}: {reason}",
                    [{
                        "player_id": player_ID,
                        "action": action,
                        "description": description,
                    }],
                )
            )

        if state.age != age or state.game_over:
            print(f"  Age {age} finished; military conflicts resolved.")
        print_player_status(state)

    if normal_rounds != 18:
        raise RuntimeError(f"The game ended after {normal_rounds} normal rounds, expected 18.")

    print(f"\nGame finished: {normal_rounds} normal rounds, {extra_choices} extra choices.")
    print("Final scores:")
    for player_ID, player in enumerate(state.players):
        breakdown, total = score(state, player_ID)
        print(f"  Player {player_ID} ({player['wonder']['name']}): {total} VP")
        print(f"    Breakdown: {breakdown}")
    replay = {
        "schema_version": 1, 
        "seed": seed, 
        "wonder_selection": wonder_selection, 
        "frames": history, 
    }

    path = Path("replays") / "last_game.json"
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file: 
        json.dump(
            replay, 
            file, 
            indent=2, 
            ensure_ascii=False,
        )

    print(f"Replay saved to {path}")
    return state


def parse_wonders(values, definitions):
    if len(values) != 3:
        raise ValueError("Choose exactly three Wonders.")
    names = {name.casefold(): name for name in definitions}
    selection = []
    for value in values:
        if ":" not in value:
            raise ValueError(f"Use CITY:SIDE, for example Alexandria:A; received {value!r}.")
        city, side = value.rsplit(":", 1)
        name = names.get(city.strip().casefold())
        side = side.strip().upper()
        if name is None or side not in definitions[name]:
            raise ValueError(f"Unknown Wonder {value!r}. Use --list-wonders to see choices.")
        selection.append((name, side))
    if len({name for name, side in selection}) != 3:
        raise ValueError("Choose three different cities, with one side per city.")
    return selection


def main():
    parser = argparse.ArgumentParser(description="Print a three-player game with random agents.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--wonders", nargs=3, metavar="CITY:SIDE", default=DEFAULT_WONDERS)
    parser.add_argument("--list-wonders", action="store_true")
    args = parser.parse_args()
    definitions = load_wonders()
    if args.list_wonders:
        for name, sides in definitions.items():
            print("  ".join(f"{name}:{side}" for side in sides))
        return
    try:
        selection = parse_wonders(args.wonders, definitions)
    except ValueError as error:
        parser.error(str(error))
    run_game(selection, seed=args.seed)


if __name__ == "__main__":
    main()
