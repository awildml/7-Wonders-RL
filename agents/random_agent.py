import numpy as np

class RandomAgent:
    def __init__(self, seed=None):
        self.rng = np.random.default_rng(seed)

    def act(self, observation):
        legal_action_ids = np.flatnonzero(observation["action_mask"])

        if legal_action_ids.size == 0:
            raise ValueError("RandomAgent cannot act when no legal actions are available")

        return int(self.rng.choice(legal_action_ids))