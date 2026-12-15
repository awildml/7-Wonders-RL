"""Experiment settings and the functions that build paths and RLlib config."""

from dataclasses import asdict
from functools import partial
from pathlib import Path


EXPERIMENT = {
    "name": "random_win_on_ppo_win_500",
    "seed": 42,
    "game": {
        "players": [
            {"policy": "learner", "wonder": None},
            {"policy": "frozen_opponent", "wonder": None},
            {"policy": "frozen_opponent", "wonder": None},
        ],
    },
    "policies": {
        "learner": {"type": "ppo", "trainable": True},
        "frozen_opponent": {
            "type": "ppo",
            "trainable": False, 
            "checkpoint": (
                "runs/random_win/"
                "ppo_seed42_20261207T160025638406Z/policies/iteration_000100"
            )
        },
        "random": {"type": "random", "trainable": False},
    },
    "reward": {
        "mode": "win",
        "win_weight": 1.0,
        "margin_weight": 0.05,
        "margin_scale": 20.0,
    },
    "model": {
        "fcnet_hiddens": [64, 64],
        "fcnet_activation": "relu",
    },
    "ppo": {
        "lr": 3e-4,
        "train_batch_size_per_learner": 1024,
        "minibatch_size": 128,
        "num_epochs": 4,
        "gamma": 1.0,
    },
    "training": {
        "iterations": 500,
        "num_gpus_per_learner": 1,
        "checkpoint_every": 50,
    },
    "evaluation": {
        "focus_agent": "player_0",
        "every": 50,
        "games": 200,
        "seed_start": 10000,
        "record_games": 5,
    },
    "output": {
        # Relative paths start at the project root. Absolute paths also work.
        "runs_root": "runs",
        "results_root": "results",
        "replays_root": "replays",
    },
}
EXPERIMENT["policies"]["learner"]["checkpoint"] = (
    EXPERIMENT["policies"]["frozen_opponent"]["checkpoint"]
)

def get_output_roots(settings, project_root=None):
    """Resolve output folders without creating them or importing Ray/PyTorch."""
    project_root = (
        Path(project_root).resolve()
        if project_root is not None
        else Path(__file__).resolve().parents[1]
    )
    roots = {}
    for key in ("runs_root", "results_root", "replays_root"):
        value = settings["output"][key]
        if not isinstance(value, (str, Path)) or not str(value).strip():
            raise ValueError(f"output.{key} must be a non-empty folder path")
        roots[key] = (project_root / Path(value).expanduser()).resolve()
    return roots


def get_run_paths(settings, run_id, project_root=None):
    """Give one experiment/run separate folders for weights, CSVs and replays."""
    experiment = settings["name"]
    for label, value in (("Experiment name", experiment), ("Run ID", run_id)):
        if (
            not isinstance(value, str)
            or not value.strip()
            or value in (".", "..")
            or any(character in value for character in "/\\:")
        ):
            raise ValueError(f"{label} must be a single folder name")
    roots = get_output_roots(settings, project_root)
    return {
        "run_dir": roots["runs_root"] / experiment / run_id,
        "results_dir": roots["results_root"] / experiment / run_id,
        "replays_dir": roots["replays_root"] / experiment / run_id,
        "latest_replay_path": roots["replays_root"] / "last_game.json",
    }


def policy_mapping_fn(agent_id, *args, agent_to_policy, **kwargs):
    return agent_to_policy[agent_id]


def build_module_specs(settings):
    # Load training dependencies only when building a training configuration.
    # The viewer and random-results script only need EXPERIMENT and the paths.
    from ray.rllib.core.rl_module.default_model_config import DefaultModelConfig
    from ray.rllib.core.rl_module.rl_module import RLModuleSpec

    from agents.ppo_agent import MaskedPPOTorchRLModule
    from agents.masked_random_agent import MaskedRandomTorchRLModule

    module_classes = {
        "ppo": MaskedPPOTorchRLModule,
        "random": MaskedRandomTorchRLModule,
    }
    module_specs = {}
    for policy_id, policy in settings["policies"].items():
        policy_type = policy["type"]
        if policy_type not in module_classes:
            raise ValueError(f"Unknown policy type: {policy_type}")
        if policy_type == "random" and policy["trainable"]:
            raise ValueError(f"Random policy '{policy_id}' cannot be trainable")
        arguments = {"module_class": module_classes[policy_type]}
        if policy_type == "ppo":
            arguments["model_config"] = asdict(
                DefaultModelConfig(**settings["model"])
            )
        module_specs[policy_id] = RLModuleSpec(**arguments)
    return module_specs


def build_ppo_config(settings):
    from ray.rllib.algorithms.ppo import PPOConfig
    from ray.rllib.core.rl_module.multi_rl_module import MultiRLModuleSpec
    from ray.tune.registry import register_env

    from rl_env.rllib_env import make_rllib_env

    players = settings["game"]["players"]
    agent_to_policy = {
        f"player_{index}": player["policy"]
        for index, player in enumerate(players)
    }
    module_specs = build_module_specs(settings)
    for agent_id, policy_id in agent_to_policy.items():
        if policy_id not in module_specs:
            raise ValueError(
                f"{agent_id} references undefined policy '{policy_id}'"
            )

    register_env("seven_wonders", make_rllib_env)
    return (
        PPOConfig()
        .environment(
            "seven_wonders",
            env_config={
                "num_players": len(players),
                "wonder_selection": [player["wonder"] for player in players],
                "reward": settings["reward"],
            },
            disable_env_checking=True,
        )
        .framework("torch")
        .multi_agent(
            policies=set(module_specs),
            policy_mapping_fn=partial(
                policy_mapping_fn, agent_to_policy=agent_to_policy,
            ),
            policies_to_train=[
                policy_id
                for policy_id, policy in settings["policies"].items()
                if policy["trainable"]
            ],
        )
        .rl_module(
            rl_module_spec=MultiRLModuleSpec(rl_module_specs=module_specs),
        )
        .env_runners(
            num_env_runners=0,
            num_envs_per_env_runner=1,
            explore=True,
        )
        .learners(
            num_learners=0,
            num_gpus_per_learner=settings["training"]["num_gpus_per_learner"],
        )
        .debugging(seed=settings["seed"])
        .training(**settings["ppo"])
    )
