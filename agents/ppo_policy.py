"""Inference adapter: a frozen PPO module with the same act() API as RandomAgent."""

from copy import deepcopy
from pathlib import Path

import numpy as np
from pyarrow.fs import LocalFileSystem
import torch
from ray.rllib.core import Columns
from ray.rllib.core.rl_module.rl_module import RLModule, RLModuleSpec 


class PPOAgent:
    """Choose the highest-scoring legal action using a frozen CPU module."""

    def __init__(self, frozen_module):
        self.module = frozen_module.to("cpu")
        self.module.eval()
        self.module.requires_grad_(False)

    @torch.no_grad()
    def act(self, observation):
        mask = np.asarray(observation["action_mask"])
        if not (mask == 1).any():
            raise ValueError("PPOAgent cannot act without a legal action")

        batch = {
            Columns.OBS: {
                "observation": torch.as_tensor(
                    observation["observation"], dtype=torch.float32,
                ).unsqueeze(0),
                "action_mask": torch.as_tensor(mask).unsqueeze(0),
            },
        }
        outputs = self.module.forward_inference(batch)
        logits = outputs[Columns.ACTION_DIST_INPUTS]
        if logits.shape != (1, mask.size):
            raise ValueError("PPO logits and the observation's action mask differ in size")
        if not torch.isfinite(logits).all():
            raise ValueError("PPO returned non-finite action logits")

        action_id = int(logits.argmax(dim=-1).item())
        if mask[action_id] != 1:
            raise ValueError("PPO selected an illegal action; check the masking module")
        return action_id

    @classmethod
    def from_module(cls, source_module):
        """Copy weights; never change the training module's mode or gradients."""
        if source_module is None:
            raise ValueError("The learner module was not found")

        spec = deepcopy(RLModuleSpec.from_module(source_module))
        spec.inference_only = True
        # Creating a network initializes random weights before we replace them.
        # Preserve training's CPU Torch RNG stream around that initialization.
        with torch.random.fork_rng(devices=[]):
            frozen = spec.build()
        frozen.set_state(deepcopy(source_module.get_state(inference_only=True)))
        return cls(frozen)

    @classmethod
    def from_checkpoint(cls, policy_path):
        """Load an inference-policy checkpoint saved by the training script."""
        with torch.random.fork_rng(devices=[]):
            module = RLModule.from_checkpoint(
                Path(policy_path).resolve(), filesystem=LocalFileSystem(),
            )
        return cls(module)

    def save(self, policy_path):
        """Use an explicit local filesystem, including for Windows drive paths."""
        return self.module.save_to_path(
            Path(policy_path).resolve(), filesystem=LocalFileSystem(),
        )
