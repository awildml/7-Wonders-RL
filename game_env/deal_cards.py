import random
from copy import deepcopy
from .data import load_cards 
                
class Deal_Cards: 
    def __init__(self, age, players, *, rng=None, definitions=None): 
        self.age = age 
        self.players = players 
        self.rng = rng if rng is not None else random.Random() 
        self.definitions = definitions if definitions is not None else load_cards() 
        self.load_age_deck() 

    def _instance(self, card, colour, identifier): 
        result = deepcopy(card) 
        result["id"] = identifier 
        result["definition_id"] = f"{self.age}:{card['name']}"
        result["colour"] = colour 

        return result 

    def load_age_deck(self): 
        deck = []

        for minimum in range(3, self.players+1): 
            group = self.definitions[f"age {self.age}"][f"{minimum}_players"]

            for colour, cards in group.items(): 
                for number, card in enumerate(cards, 1):
                    deck.append(
                        self._instance(
                            card, colour, f"age{self.age}_{minimum}_{colour}_{number}"
                        )
                    )

        if self.age == "III": 
            guild_pool = [(i, card) for i, card in enumerate(self.definitions["purple"], 1)]

            for number, card in self.rng.sample(guild_pool, self.players+2): 
                deck.append(self._instance(card, "purple", f"ageIII_purple_{number}"))

        self.deck = deck
        return deck 

    def shuffle_deck(self): 
        self.rng.shuffle(self.deck) 
        return self.deck 

    def deal_hands(self): 
        hands = [[] for _ in range(self.players)]

        for _ in range(7): 
            for hand in hands: 
                hand.append(self.deck.pop())

        self.hands = hands 
        return hands 