import gymnasium as gym 
import numpy as np 
from agents.random_agent import RandomAgent 
from .seven_wonders_env import SevenWondersAECEnv

class SingleAgentSevenWondersEnv(gym.Env): 
    def __init__(self, num_players=3, learner_name="player_0", wonder_selection=None):

        super().__init__()
        self.num_players = num_players
        self.learner_name = learner_name
        self.wonder_selection = wonder_selection

        self.aec_env = SevenWondersAECEnv(num_players, wonder_selection) 

        if self.learner_name not in self.aec_env.possible_agents: 
            raise ValueError("Agent name not found") 

        self.action_space = self.aec_env.action_space(learner_name) 
        self.observation_space = self.aec_env.observation_space(learner_name)["observation"]

    def reset(self): 

        