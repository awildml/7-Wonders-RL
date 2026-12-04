from copy import deepcopy 
import numpy as np 

from game_env.constants import AGES 
from game_env.planning import get_legal_actions

def get_max_trade_cost(card_definitions, wonder_definitions): 
    sources = [] 

    for age in AGES: 
        for player_group in card_definitions[f"age {age}"].values(): 
            for cards in player_group.values(): 
                sources.extend(cards)

    sources.extend(card_definitions["purple"]) 

    for sides in wonder_definitions.values(): 
        for wonder in sides.values(): 
            sources.extend(wonder["stages"]) 

    maximum_resources = max(
        (
            sum(source["cost"]["resources"].values())
            for source in sources 
        ),
        default = 0,
    )

    return 2 * maximum_resources

def build_action_catalogue(card_index, max_trade_cost, max_hand_cards=7): 
    payment_options = [
        (left, right)
        for left in range(max_trade_cost + 1)
        for right in range(max_trade_cost - left + 1) 
    ]

    catalogue = [] 

    for position in range(max_hand_cards): 
        catalogue.append(("discard_card", position, 0, 0))

        for kind in ("construct_card", "construct_wonder"): 
            for left, right in payment_options: 
                catalogue.append((kind, position, left, right)) 

    for definition_id in sorted(card_index, key=card_index.get): 
        catalogue.append((
            "construct_from_discard", 
            definition_id, 
            0, 
            0,
        )) 

    return catalogue 

def build_legal_action_lookup(observation, action_index): 
    hand_positions = { 
        card["id"]: position 
        for position, card in enumerate(observation["hand"]) 
    }

    discard_definitions = {
        card["id"]: card["definition_id"]
        for card in observation["discard_options"] 
    }

    lookup = {} 

    for action in observation["legal_actions"]: 
        kind = action["type"]
        card_id = action["card_id"] 
        payment = action["payment"]

        if kind == "construct_from_discard": 
            location = discard_definitions[card_id] 
        else: 
            location = hand_positions[card_id] 

        template = (
            kind,
            location, 
            payment["left"], 
            payment["right"], 
        )

        action_id = action_index[template] 

        if action_id in lookup: 
            if lookup[action_id]["payment"] != payment: 
                raise ValueError("Different payment plans mapped to the same action ID") 
            continue 

        lookup[action_id] = deepcopy(action) 

    return lookup

def build_action_mask(action_count, legal_lookup): 
    mask = np.zeros(action_count, dtype=np.int8)

    for action_id in legal_lookup: 
        mask[action_id] = 1 

    return mask 