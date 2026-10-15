import json
from pathlib import Path
import random

def assign_wonders(players):
    path = Path(__file__).with_name("wonders.json")
    with path.open(encoding="utf-8") as file: 
        wonders = json.load(file) 

    selected_names = random.sample(list(wonders), k=players)
    assigned_wonders = []

    for name in selected_names: 
        side = random.choice(("A", "B"))
        assigned_wonders.append(wonders[name][side])

    return assigned_wonders