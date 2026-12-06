import torch 
from ray.rllib.algorithms.ppo.torch.default_ppo_torch_rl_module import DefaultPPOTorchRLModule
from ray.rllib.core import Columns

def mask_action_logits(logits, action_mask): 
    if logits.shape != action_mask.shape: 
        raise ValueError("Actions mask and logits differ in size") 
    action_mask_bool = action_mask == 1

    if action_mask_bool.any(dim=-1).all() == False: 
        raise ValueError("No legal actions in some rows")

    illegal_logit = torch.finfo(logits.dtype).min 

    return logits.masked_fill(~action_mask_bool, illegal_logit)

class MaskedPPOTorchRLModule(DefaultPPOTorchRLModule): 
    def __init__(self, observation_space, **kwargs): 
        self.full_observation_space = observation_space
        self.feature_space = self.full_observation_space["observation"]

        super().__init__(observation_space=self.feature_space, **kwargs)
        self.observation_space = self.full_observation_space 

    def _prepare_batch(self, batch): 
        observation = batch[Columns.OBS]["observation"]
        action_mask = batch[Columns.OBS]["action_mask"] 

        prepared_batch = batch.copy() 
        prepared_batch[Columns.OBS] = observation 
        return prepared_batch, action_mask 

    