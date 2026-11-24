"""Load JSON definitions into Python dictionaries/lists once"""

import json
from functools import lru_cache
from pathlib import Path 

@lru_cache(maxsize = 2)
def _load(filename):
    with Path(__file__).with_name(filename).open(encoding="utf-8") as file: 
        return json.load(file) 

def load_cards(): 
    return _load("cards.json") 

def load_wonders(): 
    return _load("wonders.json") 

