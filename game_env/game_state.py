from copy import deepcopy
import random 

from .constants import COLOURS, NORMAL 
from .data import load_cards 

class GameState:
    def __init__(self, num_players, hands, assigned_wonders, *, rng=None, card_definitions=None): 
        self.age = "I"
        self.round_number = 1
        self.num_players = num_players
        self.phase = NORMAL 
        self.game_over = False

        self.discard_pile = []
        self.pending_actions = {}
        self.pending_wonder_choice = None 

        self.rng = rng if rng is not None else random.Random() 
        self._card_definitions = card_definitions if card_definitions is not None else load_cards() 
        self._turn_sources = []
        self._discard_choice_queue = [] 
        self._last_card_queue = [] 
        self._turn_kind = NORMAL 
        self._resolved_conflict_ages = set() 
        self._dealt_card_ids = {card["id"] for hand in hands for card in hand}

        self.players = []
        for player_ID, (hand, wonder) in enumerate(zip(hands, assigned_wonders)):
            self.players.append({
                "id": player_ID, 
                "wonder": deepcopy(wonder), 
                "completed_stages": 0,
                "buried_cards": [],
                "coins": 3,
                "hand": deepcopy(hand),
                "built": [],
                "shields": 0,
                "defeat_tokens": 0,
                "win_tokens": 0,
                "military_tokens": {
                    "I": [],
                    "II": [],
                    "III": [],
                },
                "cards_colour": dict.fromkeys(COLOURS, 0),
            })
        self.assigned_wonders = [player["wonder"] for player in self.players]