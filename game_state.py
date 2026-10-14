class GameState:
    def __init__(self, num_players, hands): 
        self.age = "I"
        self.round_number = 1
        self.discard_pile = []
        self.players = []

        for player in range(num_players): 
            player_status = {
                "id": player,
                "coins": 3,
                "hand": hands[player],
                "built": []
            }
            self.players.append(player_status) 