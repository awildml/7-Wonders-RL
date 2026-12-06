import gymnasium as gym 
from ray.rllib.env.wrappers.pettingzoo_env import PettingZooEnv 
import numpy as np 
from agents.random_agent import RandomAgent 
from .seven_wonders_env import SevenWondersAECEnv

def make_rllib_env(configuration): 
    num_players = configuration.get("num_players", 3)
    wonder_selection = configuration.get("wonder_selection", None)
    return PettingZooEnv(SevenWondersAECEnv(num_players, wonder_selection))

