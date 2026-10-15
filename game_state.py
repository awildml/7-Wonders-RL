class GameState:
    def __init__(self, num_players, hands, assigned_wonders): 
        self.age = "I"
        self.round_number = 1
        self.num_players = num_players
        self.discard_pile = []
        self.players = []
        self.assigned_wonders = assigned_wonders

        for player in range(num_players): 
            player_status = {
                "id": player,
                "wonder": assigned_wonders[player], 
                "completed_stages": 0,
                "buried_cards": [],
                "coins": 3,
                "hand": hands[player],
                "built": []
            }
            self.players.append(player_status) 