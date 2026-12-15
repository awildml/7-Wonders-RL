import numpy as np 

from game_env.constants import(
    COLOURS, 
    NORMAL,
    RESOLVING,
    DISCARD_BUILD,
    LAST_CARD,
    GAME_OVER,
    AGES,
    RESOURCES
)

AGE_CODES = {"I": 1, "II": 2, "III": 3} 

PHASE_CODES = {
    NORMAL: 0,
    DISCARD_BUILD: 1,
    LAST_CARD: 2, 
    RESOLVING: 3, 
    GAME_OVER: 4
}

MAX_HAND_CARDS = 7 
MAX_WONDER_STAGES = 4

# Printed cost: coins + resources, then one free-chain flag
HAND_DETAIL_SIZE = 2 + len(RESOURCES) 

# Starting resources + stage rows: exists, coins, resources
WONDER_DETAIL_SIZE = len(RESOURCES) + MAX_WONDER_STAGES * (2 + len(RESOURCES)) 

def encode_cost(cost): 
    """Return [coins, resource quantities in RESOURCES order]."""
    encoded = np.zeros(
        1 + len(RESOURCES),
        dtype = np.float32,
    )

    encoded[0] = cost["coins"] 

    for resource, amount in cost["resources"].items():
        column = 1 + RESOURCES.index(resource) 
        encoded[column] = amount 

    return encoded

def encode_hand_details(observation, max_cards=MAX_HAND_CARDS): 
    """One row per hand slot: [coins, resource quantities..., free_chain]"""
    hand = observation["hand"] 

    if len(hand) > max_cards: 
        raise ValueError(
            f"Hand contains more than {max_cards} cards"
        )

    # Find the player whose private hand this observation contains
    player = next(
        player 
        for player in observation["players"]
        if player["id"] == observation["player_id"] 
    )

    # Names of free chains this player's constructed cards unlocks 
    unlocked_chains = {
        name 
        for card in player["built"]
        for name in card.get("chains_to", [])
    }

    encoded = np.zeros(
        (max_cards, HAND_DETAIL_SIZE),
        dtype=np.float32,
    )

    for position, card in enumerate(hand): 
        encoded[position, :-1] = encode_cost(card["cost"]) 
        encoded[position, -1] = float(card["name"] in unlocked_chains) 

    return encoded 

def encode_public_features(observation): 
    '''
    Numerical encodings of game information. For a three player game, encode_public_features returns an array of size 44: 
    1-5: game information
    6-11, 19-24, 32-37: coins, shields, win tokens, defeat tokens, completed stages, hand size
    12-18, 25-31, 38-44: number of cards in each colour
    '''
    active_player = observation["active_wonder_player"] 

    features = [
        AGE_CODES[observation["age"]], 
        observation["round_number"], 
        observation["player_id"],
        PHASE_CODES[observation["phase"]],
        -1 if active_player is None else active_player 
    ]

    for player in observation["players"]: 
        features.extend([
            player["coins"], 
            player["shields"],
            player["win_tokens"],
            player["defeat_tokens"],
            player["completed_stages"],
            player["hand_size"],
        ]) 

        features.extend(
            player["cards_colour"][colour]
            for colour in COLOURS    
        )

    return np.asarray(features, dtype=np.float32) 

def build_card_index(definitions):
    '''One-hot encoding of all cards in play''' 
    definition_ids = set() 

    for age in AGES: 
        for player_group in definitions[f"age {age}"].values(): 
            for cards in player_group.values(): 
                for card in cards: 
                    definition_ids.add(f"{age}:{card["name"]}")

    for card in definitions["purple"]: 
        definition_ids.add(f"III:{card['name']}")

    return {
        definition_id: index 
        for index, definition_id in enumerate(sorted(definition_ids))
    }

def encode_hand(hand, card_index, max_cards=7): 
    if len(hand) > max_cards: 
        raise ValueError("Hand contains more than 7 cards")

    encoded = np.zeros((max_cards, len(card_index)), dtype=np.float32) 

    for position, card in enumerate(hand): 
        index = card_index[card["definition_id"]]
        encoded[position, index] = 1

    return encoded 

def encode_built_cards(observation, card_index): 
    players = observation["players"]

    encoded = np.zeros(
        (len(players), len(card_index)),
        dtype=np.float32
    )

    for player_position, player in enumerate(players): 
        for card in player["built"]: 
            column = card_index[card["definition_id"]]
            encoded[player_position, column] += 1

    return encoded

def build_wonder_index(definitions): 
    names = [
        wonder["name"]
        for sides in definitions.values()
        for wonder in sides.values() 
    ]

    if len(names) != len(set(names)): 
        raise ValueError("Wonder sides do not have unique names") 

    return {
        name: index 
        for index, name in enumerate(sorted(names))  
    }

def encode_wonders(observation, wonder_index): 
    players = observation["players"] 

    encoded = np.zeros(
        (len(players), len(wonder_index)),
        dtype=np.float32
    )

    for player_position, player in enumerate(players): 
        name = player["wonder"]["name"] 
        column = wonder_index[name] 
        encoded[player_position, column] = 1 

    return encoded 

def encode_wonder_details(definition):
    """
    Starting production, followed by four stage rows:
    [exists, coins, resource quantities...]
    """
    stages = definition["stages"]

    if len(stages) > MAX_WONDER_STAGES:
        raise ValueError(
            "Wonder has more stages than the encoder supports"
        )

    production_encoded = np.zeros(
        len(RESOURCES),
        dtype=np.float32,
    )

    costs_encoded = np.zeros(
        (MAX_WONDER_STAGES, 2 + len(RESOURCES)),
        dtype=np.float32,
    )

    for resource, amount in definition["starting_production"].items():
        column = RESOURCES.index(resource)
        production_encoded[column] = amount

    for stage_num, stage in enumerate(stages):
        costs_encoded[stage_num, 0] = 1
        costs_encoded[stage_num, 1:] = encode_cost(stage["cost"])

    return np.concatenate([
        production_encoded,
        costs_encoded.ravel(),
    ])

def encode_discard_options(observation, card_index): 
    encoded = np.zeros(len(card_index), dtype=np.float32)

    for card in observation["discard_options"]: 
        column = card_index[card["definition_id"]]
        encoded[column] += 1

    return encoded 


def encode_observation(observation, card_index, wonder_index):
    """Combine all features into one flat float32 array."""

    wonder_details = np.stack([
        encode_wonder_details(player["wonder"])
        for player in observation["players"]
    ])

    return np.concatenate([
        encode_public_features(observation),

        encode_hand(
            observation["hand"],
            card_index,
            max_cards=MAX_HAND_CARDS,
        ).ravel(),

        encode_hand_details(observation).ravel(),

        encode_built_cards(
            observation,
            card_index,
        ).ravel(),

        encode_wonders(
            observation,
            wonder_index,
        ).ravel(),

        wonder_details.ravel(),

        np.asarray(
            [observation["discard_count"]],
            dtype=np.float32,
        ),

        encode_discard_options(
            observation,
            card_index,
        ),
    ])