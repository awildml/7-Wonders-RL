from copy import deepcopy 
import random 

from .data import load_wonders

def assign_wonders(players, *, rng=None, definitions=None, selection=None):
    rng = rng if rng is not None else random.Random() 
    definitions = definitions if definitions is not None else load_wonders() 
    selection = [None] * players if selection is None else list(selection) 

    if len(selection) != players: 
        raise ValueError("Wonder selection not equal to num_players")

    reserved = []

    for entry in selection: 
        if entry is not None: 
            name, side = entry 
            if name not in definitions or side not in definitions[name]: 
                raise ValueError(f"Unknown Wonder selection: {entry}") 

            reserved.append(name) 

    if len(reserved) != len(set(reserved)): 
        raise ValueError("Players must have different wonders") 

    remaining = [name for name in definitions if name not in reserved]
    needed = sum(entry is None for entry in selection) 
    random_names = iter(rng.sample(remaining, k=needed)) 

    assigned = []

    for entry in selection: 
        if entry is None: 
            entry = (next(random_names), rng.choice(("A", "B")))

        name, side = entry 
        assigned.append(deepcopy(definitions[name][side]))

    return assigned