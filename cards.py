import random
import json
from pathlib import Path 

def load_age_deck(age, players): 
    path = Path(__file__).with_name("cards.json")
    with path.open(encoding="utf-8") as file: 
        definitions = json.load(file) 

    group = definitions[f"age {age}"][f"{players}_players"]
    deck = []

    for colour, cards in group.items(): 
        for number, card in enumerate(cards, start=1):
            deck_card = card.copy() 
            deck_card["colour"] = colour
            deck_card["id"] = f"age{age}_{colour}_{number}"
            deck.append(deck_card) 

    if age == "III": 
        selected_guilds = random.sample(
            definitions["purple"],
            k = players +2
        )

        for number, card in enumerate(selected_guilds, start=1):
            deck_card = card.copy()
            deck_card["colour"] = colour 
            deck_card["id"] = f"age{age}_purple_{number}"
            deck.append(deck_card)

    return deck

# Test
if __name__ == "__main__": 
    deck = load_age_deck("III", 3)
    print(f"loaded {len(deck)} cards")

    for card in deck: 
        print(card["id"], card["name"], card["colour"])

