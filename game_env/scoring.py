'''
Scoring logic 
'''

from itertools import product 

from .constants import SCIENCE_SYMBOLS
from .effects import get_special_victory_points

def green_VP_calculator(science_effects): 
    symbols = dict.fromkeys(SCIENCE_SYMBOLS, 0) 
    choices = [] 

    for effect in science_effects: 
        if effect["type"] == "fixed": 
            for symbol, amount in effect["symbols"].items(): 
                symbols[symbol] += amount 

        elif effect["type"] == "choose": 
            choices.append(tuple(effect["symbols"].items())) 

    best = 0

    for combination in product(*choices): 
        candidate = symbols.copy() 

        for symbol, amount in combination: 
            candidate[symbol] += amount 

        points = sum(amount ** 2 for amount in candidate.values()) + 7 * min(candidate.values()) 
        best = max(best, points) 

    return best 


def score(state, player_ID): 
    player = state.players[player_ID] 

    breakdown = dict.fromkeys(("red", "coin", "wonder", "blue", "yellow", "purple", "green"), 0) 
    breakdown["red"] = player["win_tokens"] - player["defeat_tokens"]
    breakdown["coin"] = player["coins"] // 3

    science = [] 

    sources = [("wonder", stage) for stage in player["wonder"]["stages"][:player["completed_stages"]]]
    sources += [(card["colour"], card) for card in player["built"]]

    for category, source in sources: 
        effects = source["effects"] 
        points = effects.get("points", 0) + get_special_victory_points(state, player_ID, source)

        if points: 
            breakdown.setdefault(category, 0) 
            breakdown[category] += points 
        if "science" in effects: 
            science.append(effects["science"]) 
    breakdown["green"] += green_VP_calculator(science) 
    return breakdown, sum(breakdown.values())

def get_winners(state): 
    if not state.game_over:
        raise ValueError("Cannot determine winner, game has not finished") 

    rankings = [] 

    for player_id, player in enumerate(state.players): 
        _, total = score(state, player_id) 
        rankings.append((total, player["coins"])) 

    best_ranking = max(rankings) 

    return [
        player_id
        for player_id, ranking in enumerate(rankings) 
        if ranking == best_ranking 
    ]