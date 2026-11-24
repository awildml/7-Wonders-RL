from copy import deepcopy 
import random 

from .data import load_wonders

def assign_wonders(players, *, rng=None, definitions=None, selection=None):
    rng = rng if rng is not None else random.Random() 
    definitions = definitions if definitions is not None else load_wonders() 

    if selection is None: 
        names = rng.sample(list(definitions), players) 
        selection = [(name, rng.choice(("A", "B"))) for name in names]

    return [deepcopy(definitions[name][side]) for name, side in selection]