class GameState:
    def __init__(self, num_players, hands, assigned_wonders): 
        self.age = "I"
        self.round_number = 1
        self.num_players = num_players
        self.discard_pile = []
        self.players = []
        self.assigned_wonders = assigned_wonders
        self.pending_actions = {}
        self.game_over = False
        self.pending_wonder_choice = None 

        for player in range(num_players): 
            player_status = {
                "id": player,
                "wonder": assigned_wonders[player], 
                "completed_stages": 0,
                "buried_cards": [],
                "coins": 3,
                "hand": hands[player],
                "built": [],
                "shields": 0,
                "defeat_tokens": 0,
                "win_tokens": 0,
                "cards_colour": {
                    "brown": 0,
                    "grey": 0,
                    "yellow": 0,
                    "blue": 0,
                    "green": 0,
                    "red": 0,
                    "purple": 0
                }
            }
            self.players.append(player_status) 