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

    def _forward_inference(self, batch, **kwargs): 
        prepared_batch, action_mask = self._prepare_batch(batch) 
        outputs = super()._forward_inference(prepared_batch, **kwargs) 

        logits = outputs[Columns.ACTION_DIST_INPUTS]
        outputs[Columns.ACTION_DIST_INPUTS] = mask_action_logits(logits, action_mask) 

        return outputs 

    def _forward_exploration(self, batch, **kwargs):
        prepared_batch, action_mask = self._prepare_batch(batch) 
        outputs = super()._forward_exploration(prepared_batch, **kwargs)

        logits = outputs[Columns.ACTION_DIST_INPUTS] 
        outputs[Columns.ACTION_DIST_INPUTS] = mask_action_logits(logits, action_mask) 

        return outputs 
    
    def _forward_train(self, batch, **kwargs):
        prepared_batch, action_mask = self._prepare_batch(batch)

        # Ignored bootstrap/padding rows do not represent action decisions.
        if Columns.LOSS_MASK in batch:
            action_mask = action_mask.clone()
            ignored_rows = ~batch[Columns.LOSS_MASK].bool()
            action_mask[ignored_rows] = 1

        outputs = super()._forward_train(prepared_batch, **kwargs)

        outputs[Columns.ACTION_DIST_INPUTS] = mask_action_logits(
            outputs[Columns.ACTION_DIST_INPUTS],
            action_mask,
        )

        return outputs

    def compute_values(self, batch, embeddings = None):
        if isinstance(batch[Columns.OBS], dict): 
            prepared_batch, _ = self._prepare_batch(batch) 
        else:
            prepared_batch = batch 

        return super().compute_values(prepared_batch, embeddings=embeddings) 
        