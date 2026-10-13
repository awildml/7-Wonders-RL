import random
import json
from pathlib import Path 
import pytest

from deal_cards import Deal_Cards


# Test
def test_decksize(): 
    players = 3
    ages = ["I", "II", "III"]
    for age in ages: 
        game_deck = Deal_Cards(age, players)
        print(f"loaded {len(game_deck.deck)} cards")

def test_deckcards(): 
    game_deck = Deal_Cards("I", 6)
    print(f"loaded {len(game_deck.deck)} cards")
    for card in game_deck.deck: 
        print(card["id"], card["name"], card["colour"])

def test_shuffle():
    game_deck = Deal_Cards("I", 6)
    shuffled_deck = game_deck.shuffle_deck()
    print("shuffled deck:")
    for card in shuffled_deck: 
        print(card["id"], card["name"], card["colour"])

def test_hands(): 
    game_deck = Deal_Cards("I", 3)
    hands = game_deck.deal_hands()
    for i in range(len(hands)): 
        print(f"Player {i}:")
        for card in hands[i]:
            print(card["id"], card["name"], card["colour"])

