'''
Scoring logic 
'''
from effects import get_special_victory_points
from itertools import product 

def green_VP_calculator(science_effects): 
    symbols = {"gear": 0, "mason": 0, "script": 0}
    choices = [] 

    for effect in science_effects: 
        if effect["type"] == "fixed": 
            for symbol, amount in effect["symbols"].items(): 
                symbols[symbol] += amount 

        elif effect["type"] == "choose": 
            choices.append(list(effect["symbols"].items())) 

    best_score = 0 

    for combination in product(*choices): 
        candidate = symbols.copy() 

        for symbol, amount in combination: 
            candidate[symbol] += amount 

        individual_score = 0 
        for amount in candidate.values(): 
            individual_score += amount ** 2 
        set_score = min(candidate.values()) * 7 

        score = individual_score + set_score
        best_score = max(score, best_score)

    return best_score 


def score(state, player_ID): 
    player = state.players[player_ID] 

    score = {"red": 0, "coin": 0, "wonder": 0, "blue": 0, "yellow": 0, "purple": 0, "green": 0}

    score["red"] = player["win_tokens"] - player["defeat_tokens"]
    score["coin"] = player["coins"] // 3

    science_effects = [] 
    # Wonder VP calculation 
    completed = player["completed_stages"]
    for stage in player["wonder"]["stages"][:completed]: 
        effects = stage["effects"] 
        score["wonder"] += stage["effects"].get("points", 0) 
        if "science" in effects: 
            science_effects.append(effects["science"]) 

    # Cards collection 
    for card in player["built"]: 
        colour = card["colour"] 
        effects = card["effects"]

        # Blue cards VP calculation 
        if colour in score: 
            score[colour] += effects.get("points", 0) 

        # Assemble green cards 
        if "science" in effects: 
            science_effects.append(effects["science"])

        if colour in ("yellow", "purple"): 
            score[colour] += get_special_victory_points(state, player_ID, card)

    # Science score calculation 
    score["green"] += green_VP_calculator(science_effects) 

    score_total = sum(score.values())
    return score, score_total 