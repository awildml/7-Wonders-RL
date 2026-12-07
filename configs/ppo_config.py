from dataclasses import asdict 

from ray.rllib.algorithms.ppo import PPOConfig
from ray.rllib.core.rl_module.default_model_config import DefaultModelConfig
from ray.tune.registry import register_env

from rl_env.rllib_env import make_rllib_env
from ray.rllib.core.rl_module.rl_module import RLModuleSpec
from ray.rllib.core.rl_module.multi_rl_module import MultiRLModuleSpec

from agents.ppo_agent import MaskedPPOTorchRLModule
from agents.masked_random_agent import MaskedRandomTorchRLModule

def policy_mapping_fn(agent_id, *args, **kwargs): 
    if agent_id == "player_0": 
        return "learner" 
    else: 
        return "random" 

def build_ppo_config(num_players=3, wonder_selection=None, seed=42): 
    register_env("seven_wonders", make_rllib_env) 

    config = (
        PPOConfig()
        .environment(
            "seven_wonders", 
            env_config={
                "num_players": num_players, 
                "wonder_selection":  wonder_selection,
            },
            disable_env_checking=True 
        )
        .framework("torch")
        .multi_agent(
            policies = {"learner", "random"},
            policy_mapping_fn=policy_mapping_fn,
            policies_to_train=["learner"] 
        )
        .rl_module(
            rl_module_spec=MultiRLModuleSpec(
                rl_module_specs={
                    "learner": RLModuleSpec(
                        module_class=MaskedPPOTorchRLModule,
                        model_config=asdict(
                            DefaultModelConfig(
                                fcnet_hiddens=[64, 64],
                                fcnet_activation="relu",
                            )
                        )
                    ),
                    "random": RLModuleSpec(module_class=MaskedRandomTorchRLModule),
                },
            ),
        )
        .env_runners(
            num_env_runners=0, 
            num_envs_per_env_runner=1, 
            explore=True,
        )
        .learners(
            num_learners=0,
            num_gpus_per_learner=1,
        )
        .debugging(seed=seed) 
        .training(
            lr = 3e-4,
            train_batch_size_per_learner = 1024,
            minibatch_size = 128,
            num_epochs = 4,
            gamma = 1.0,
        )
    )

    return config 