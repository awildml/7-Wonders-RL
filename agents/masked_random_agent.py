import torch

from ray.rllib.core import Columns
from ray.rllib.core.rl_module.rl_module import RLModule

from .ppo_agent import mask_action_logits


class MaskedRandomTorchRLModule(RLModule):
    """Choose uniformly among legal actions without a trainable network."""

    def _forward(self, batch, **kwargs):
        action_mask = torch.as_tensor(
            batch[Columns.OBS]["action_mask"]
        )

        logits = torch.zeros_like(
            action_mask,
            dtype=torch.float32,
        )
        masked_logits = mask_action_logits(logits, action_mask)

        distribution = torch.distributions.Categorical(
            logits=masked_logits
        )

        return {
            Columns.ACTIONS: distribution.sample(),
        }

    def _forward_train(self, batch, **kwargs):
        raise RuntimeError(
            "The random opponent must not be trained"
        )