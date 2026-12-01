from copy import deepcopy
import random 

from .actions import discard_card, construct_card, construct_wonder, construct_from_discard
from .planning import get_legal_actions, get_discard_build_actions
from .neighbours import get_RL_player_IDs, valid_player_ID
from .game_state import GameState
from .effects import apply_immediate_effects, get_completed_wonder_effects
from .deal_cards import Deal_Cards
from .assign_wonders import assign_wonders
from .constants import NORMAL, RESOLVING, DISCARD_BUILD, LAST_CARD, GAME_OVER
from .data import load_cards, load_wonders 

def create_game(num_players, *, seed=None, wonder_selection=None): 
    cards, wonders = load_cards(), load_wonders() 

    rng = random.Random(seed)
    assigned = assign_wonders(num_players, rng=rng, definitions=wonders, selection=wonder_selection)
    dealer = Deal_Cards("I", num_players, rng=rng, definitions=cards)
    dealer.shuffle_deck()

    return GameState(num_players, dealer.deal_hands(), assigned, rng=rng, card_definitions=cards)

def _enter_phase(state, phase, pending=None):
    state.phase = phase
    state.pending_wonder_choice = pending
    state.game_over = phase == GAME_OVER

def _canonical_action(state, player_ID, action): 
    if not isinstance(action, dict): 
        return None
    return next((deepcopy(candidate) for candidate in get_legal_actions(state, player_ID)
                 if candidate == action), None)

def submit_action(state, player_ID, action):
    """
    Collect actions of players into one list. 
    """
    if state.phase != NORMAL or state.game_over or not valid_player_ID(state, player_ID): 
        return False 
    if player_ID in state.pending_actions: 
        return False 
    canonical = _canonical_action(state, player_ID, action)
    if canonical is None: 
        return False
     
    state.pending_actions[player_ID] = canonical 
    return True   

def apply_action(state, player_ID, action): 
    """
    Helper for applying the selected action 
    """
    kind, card_ID = action["type"], action["card_id"]
    if kind == "discard_card": 
        discard_card(state, player_ID, card_ID)
        return None 
    if kind == "construct_card": 
        return construct_card(state, player_ID, card_ID, action["payment"])
    if kind == "construct_wonder": 
        return construct_wonder(state, player_ID, card_ID, action["payment"]) 
    if kind == "construct_from_discard": 
        return construct_from_discard(state, player_ID, card_ID)

def _record_source(state, player_ID, action, source): 
    if source is None: 
        return 
    state._turn_sources.append((player_ID, source)) 
    if (action["type"] == "construct_wonder"
        and "discard_pile_construct" in source["effects"].get("special", [])): 
        state._discard_choice_queue.append(player_ID) 

def resolve_round(state): 

    # Check unfinished actions or game over 
    if state.phase != NORMAL or state.game_over: 
        return False 
    if set(state.pending_actions) != set(range(state.num_players)): 
        return False 
    choices = state.pending_actions.copy() 

    _enter_phase(state, RESOLVING)
    state._turn_kind = NORMAL
    state._turn_sources = []
    state._discard_choice_queue = []

    for player_ID in range(state.num_players): 
        action = choices[player_ID] 
        source = apply_action(state, player_ID, action)
        _record_source(state, player_ID, action, source) 
    state.pending_actions.clear() 

    if state.round_number == 6: 
        for player in state.players: 
            if "last_card_construct" not in get_completed_wonder_effects(player): 
                state.discard_pile.extend(player["hand"]) 
                player["hand"].clear() 

    _offer_discard_choice_or_finish(state) 

    return True 

def _offer_discard_choice_or_finish(state): 
    while state._discard_choice_queue: 
        player_ID = state._discard_choice_queue.pop(0) 
        if get_discard_build_actions(state, player_ID): 
            _enter_phase(state, DISCARD_BUILD, {
                "type": "discard_pile_construct", "player_id": player_ID
            })
            return 
    finish_normal_turn(state) 


def finish_normal_turn(state): 

    sources, state._turn_sources = state._turn_sources, [] 
    for player_ID, source in sources: 
        apply_immediate_effects(state, player_ID, source) 

    if state._turn_kind == LAST_CARD: 
        _offer_last_card_or_finish_age(state) 
        return 
    if state.round_number == 6: 
        state._last_card_queue = [
            pid for pid, player in enumerate(state.players)
            if player["hand"] and "last_card_construct" in get_completed_wonder_effects(player)
        ]
        _offer_last_card_or_finish_age(state) 
        return 

    step = -1 if state.age in ("I", "III") else 1 
    old_hands = [player["hand"] for player in state.players]

    for player_ID, hand in enumerate(old_hands):
        recipient_ID = (player_ID + step) % state.num_players
        state.players[recipient_ID]["hand"] = hand 

    state.round_number += 1
    _enter_phase(state, NORMAL) 

def _offer_last_card_or_finish_age(state): 
    while state._last_card_queue: 
        player_ID = state._last_card_queue.pop(0) 
        if state.players[player_ID]["hand"]: 
            _enter_phase(state, LAST_CARD, {
                "type": "last_card_construct", "player_id": player_ID, 
            }) 
            return 
    resolve_age(state) 

def get_wonder_choice_actions(state, player_ID): 
    if state.phase not in (DISCARD_BUILD, LAST_CARD): 
        return []
    return get_legal_actions(state, player_ID) 


def submit_wonder_choice(state, player_ID, action): 
    if state.phase not in (DISCARD_BUILD, LAST_CARD) or not valid_player_ID(state, player_ID): 
        return False 
    canonical = _canonical_action(state, player_ID, action) 
    if canonical is None: 
        return False 
    previous_phase = state.phase 
    source = apply_action(state, player_ID, canonical)

    _enter_phase(state, RESOLVING) 
    if previous_phase == LAST_CARD: 
        state._turn_kind = LAST_CARD
        state._turn_sources = [] 
        state._discard_choice_queue = [] 

    _record_source(state, player_ID, canonical, source)
    _offer_discard_choice_or_finish(state) 
    return True 

def resolve_conflicts(state): 
    if state.age in state._resolved_conflict_ages: 
        return False 
    victory = {"I": 1, "II": 3, "III": 5}[state.age] 
    
    for player_ID, player in enumerate(state.players): 
        for neighbour in get_RL_player_IDs(state, player_ID): 
            other = state.players[neighbour]["shields"]
            if player["shields"] > other: 
                value = victory
                player["win_tokens"] += value
            elif player["shields"] < other: 
                value = -1
                player["defeat_tokens"] += 1
            else:
                continue

            player["military_tokens"][state.age].append(value)
    state._resolved_conflict_ages.add(state.age) 
    return True 

def resolve_age(state): 
    if (state.phase != RESOLVING or state.round_number != 6
            or any(player["hand"] for player in state.players)
            or state._turn_sources or state._discard_choice_queue or state._last_card_queue):
        raise ValueError("Turn and wonder decisions not finished before ending an Age")
    if not resolve_conflicts(state):
        raise ValueError("Military conflicts already resolved for this Age")

    if state.age == "III": 
        _enter_phase(state, GAME_OVER)
        return 
    state.age= {"I": "II", "II": "III"}[state.age] 

    dealer = Deal_Cards(state.age, state.num_players, rng=state.rng, 
                        definitions=state._card_definitions) 
    dealer.shuffle_deck() 

    for player, hand in zip(state.players, dealer.deal_hands()): 
        player["hand"] = hand 
        state._dealt_card_ids.update(card["id"] for card in hand) 
    
    state.round_number = 1
    _enter_phase(state, NORMAL) 

