import random
import json
from pathlib import Path 

class Deal_Cards: 
    def __init__(self, age, players): 
        self.age = age 
        self.players = players

        path = Path(__file__).with_name("cards.json") 
        with path.open(encoding="utf-8") as file: 
            self.definitions = json.load(file) 

        self.load_age_deck() 
    
    def load_age_deck(self): 
        deck = []
        for player_count in range(3, self.players+1): 
            group = self.definitions[
                f"age {self.age}"][f"{player_count}_players"
            ]

            for colour, cards in group.items(): 
                for number, card in enumerate(cards, start=1):
                    deck_card = card.copy() 
                    deck_card["colour"] = colour
                    deck_card["id"] = f"age{self.age}_{player_count}_{colour}_{number}"
                    deck.append(deck_card) 

        if self.age == "III": 
            selected_guilds = random.sample(
                self.definitions["purple"],
                k = self.players +2
            )

            for number, card in enumerate(selected_guilds, start=1):
                deck_card = card.copy()
                deck_card["colour"] = "purple" 
                deck_card["id"] = f"age{self.age}_purple_{number}"
                deck.append(deck_card)

        self.deck = deck
        return self.deck

    def shuffle_deck(self):
        random.shuffle(self.deck) 
        return self.deck

    def deal_hands(self): 
        hands = [[] for _ in range(self.players)]
        for _ in range(7): 
            for i in range(self.players):
                hands[i].append(self.deck.pop())
        self.hands = hands
        return self.hands 
                


