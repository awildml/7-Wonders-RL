"""Train PPO using the experiment settings in configs/ppo_config.py."""

from copy import deepcopy
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import ray
import torch
from pyarrow.fs import LocalFileSystem

from agents.ppo_policy import PPOAgent
from configs.ppo_config import EXPERIMENT, build_ppo_config, get_run_paths
from scripts.evaluate_ppo import (
    EVALUATION_MODE,
    evaluate_agent,
    load_evaluation_opponents,
    write_csv_rows,
)


def validate_settings(settings):
    """Check schedules and one learner against fixed opponents."""
    training = settings["training"]
    evaluation = settings["evaluation"]
    for label, value in (
        ("training.iterations", training["iterations"]),
        ("training.checkpoint_every", training["checkpoint_every"]),
        ("evaluation.every", evaluation["every"]),
        ("evaluation.games", evaluation["games"]),
    ):
        if type(value) is not int or value < 1:
            raise ValueError(f"{label} must be a positive integer")
    for label, value in (
        ("seed", settings["seed"]),
        ("evaluation.seed_start", evaluation["seed_start"]),
        ("evaluation.record_games", evaluation["record_games"]),
    ):
        if type(value) is not int or value < 0:
            raise ValueError(f"{label} must be a non-negative integer")
    if training["num_gpus_per_learner"] < 0:
        raise ValueError("training.num_gpus_per_learner must be non-negative")

    players = settings["game"]["players"]
    if not 3 <= len(players) <= 7:
        raise ValueError("The game must have from 3 to 7 players")
    agent_to_policy = {
        f"player_{index}": player["policy"]
        for index, player in enumerate(players)
    }
    focus = evaluation["focus_agent"]
    if focus not in agent_to_policy:
        raise ValueError(f"Unknown evaluation focus agent: {focus}")
    for agent, policy_id in agent_to_policy.items():
        if policy_id not in settings["policies"]:
            raise ValueError(f"{agent} references undefined policy '{policy_id}'")
        policy_type = settings["policies"][policy_id]["type"]
        if agent == focus and policy_type != "ppo":
            raise ValueError("The evaluation focus agent must use a PPO policy")
        if agent == focus and not settings["policies"][policy_id]["trainable"]:
            raise ValueError("The evaluation focus agent must be trainable")
        if agent != focus:
            policy = settings["policies"][policy_id]

            if policy_type not in ("random", "ppo"):
                raise ValueError(
                    f"Unsupported opponent type: {policy_type}"
                )

            if policy["trainable"]:
                raise ValueError(
                    f"Opponent policy {policy_id} must be non-trainable"
                )

            if policy_type == "ppo" and not policy.get("checkpoint"):
                raise ValueError(
                    f"Frozen opponent {policy_id} needs a checkpoint"
                )


def path_reference(path, project_root):
    """Use a portable project-relative path when possible, otherwise absolute."""
    path = Path(path).resolve()
    try:
        return path.relative_to(project_root).as_posix()
    except ValueError:
        return str(path)

def load_initial_policy_weights(algorithm, settings, project_root):
    """Load optional PPO starting weights and required frozen-opponent weights."""
    weights_by_policy = {}
    loaded_modules = {}

    for policy_id, policy in settings["policies"].items():
        checkpoint = policy.get("checkpoint")
        if policy["type"] != "ppo":
            if checkpoint:
                raise ValueError(f"Only PPO policies can load checkpoints: {policy_id}")
            continue
        if not checkpoint:
            if not policy["trainable"]:
                raise ValueError(f"Frozen policy {policy_id} needs a checkpoint")
            # A trainable PPO policy without a checkpoint starts from scratch.
            continue

        path = (
            Path(project_root) / Path(checkpoint).expanduser()
        ).resolve()
        if not path.is_dir():
            raise FileNotFoundError(f"Checkpoint folder not found: {path}")
        if path not in loaded_modules:
            loaded_modules[path] = PPOAgent.from_checkpoint(path).module
        source = loaded_modules[path]
        target = algorithm.get_module(policy_id)
        if target is None:
            raise ValueError(f"Policy module not found: {policy_id}")

        if (
            source.observation_space != target.observation_space
            or source.action_space != target.action_space
        ):
            raise ValueError(f"Checkpoint spaces differ for {policy_id}")
        source_state = source.get_state(inference_only=True)
        target_state = target.get_state(inference_only=True)
        if source_state.keys() != target_state.keys() or any(
            source_state[key].shape != target_state[key].shape
            for key in source_state
        ):
            raise ValueError(f"Checkpoint network differs for {policy_id}")

        # Each policy receives its own state; PPO updates must not share storage.
        weights_by_policy[policy_id] = deepcopy(source_state)

    if weights_by_policy:
        # Update the Learner and synchronise the modules that play the games.
        algorithm.set_weights(weights_by_policy)
        print(f"Loaded initial policy weights: {list(weights_by_policy)}", flush=True)


def main(settings, *, project_root=None):
    # Record the settings used for this run, even if EXPERIMENT changes later.
    settings = deepcopy(settings)
    validate_settings(settings)
    training = settings["training"]
    evaluation = settings["evaluation"]
    players = settings["game"]["players"]
    num_players = len(players)
    wonder_selection = [player["wonder"] for player in players]
    focus_agent = evaluation["focus_agent"]
    focus_player_id = int(focus_agent.removeprefix("player_"))
    learner_policy_id = players[focus_player_id]["policy"]

    if training["num_gpus_per_learner"] and not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA is unavailable. Set EXPERIMENT['training']"
            "['num_gpus_per_learner'] to 0 to use the CPU."
        )
    project_root = (
        Path(project_root).resolve()
        if project_root is not None else Path(__file__).resolve().parents[1]
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"ppo_seed{settings['seed']}_{timestamp}"
    paths = get_run_paths(settings, run_id, project_root)
    run_dir = paths["run_dir"]
    results_dir = paths["results_dir"]
    replays_dir = paths["replays_dir"]
    run_dir.mkdir(parents=True, exist_ok=False)
    results_dir.mkdir(parents=True, exist_ok=False)

    seeds = list(range(
        evaluation["seed_start"],
        evaluation["seed_start"] + evaluation["games"],
    ))
    manifest = {
        "run_id": run_id,
        "experiment": settings["name"],
        "settings": settings,
        "output_paths": {key: str(path) for key, path in paths.items()},
        "python_version": platform.python_version(),
        "ray_version": ray.__version__,
        "torch_version": torch.__version__,
        "evaluation_seeds": seeds,
        "evaluation_mode": EVALUATION_MODE,
        "training_replay_recording": False,
        "evaluation_replay_games_per_checkpoint": evaluation["record_games"],
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8",
    )
    print(f"Run: {run_id}", flush=True)
    print(f"Checkpoints and policies: {run_dir}", flush=True)
    print(f"CSV results: {results_dir}", flush=True)
    print(f"Evaluation replays: {replays_dir}", flush=True)

    algorithm = None
    try:
        ray.init(include_dashboard=False)
        config = build_ppo_config(settings)
        config.environment(env_config={**config.env_config, "recording": None})
        algorithm = config.build_algo()

        load_initial_policy_weights(
            algorithm,
            settings,
            project_root,
        )

        evaluation_opponents, evaluation_policy_ids = load_evaluation_opponents(
            settings, project_root, learner_name=focus_agent,
        )

        print("\nEvaluating the all-random reference...", flush=True)
        baseline, baseline_rows = evaluate_agent(
            None, seeds, num_players=num_players, learner_name=focus_agent,
            wonder_selection=wonder_selection, progress_every=50,
        )
        write_csv_rows(results_dir / "evaluation.csv", [{
            "policy": "random_reference", "iteration": 0,
            "sampled_env_steps": 0, **baseline,
        }])
        write_csv_rows(results_dir / "evaluation_games.csv", [
            {"policy": "random_reference", "iteration": 0, **row}
            for row in baseline_rows
        ])
        print(
            f"Random reference: credit={baseline['mean_win_credit']:.3f}, "
            f"VP={baseline['mean_score']:.1f}", flush=True,
        )
        best_credit = -1.0

        def evaluate_snapshot(iteration, sampled_steps):
            nonlocal best_credit
            print(
                f"\nEvaluating frozen PPO weights at iteration {iteration}...",
                flush=True,
            )
            agent = PPOAgent.from_module(algorithm.get_module(learner_policy_id))
            policy_dir = run_dir / "policies" / f"iteration_{iteration:06d}"
            agent.save(policy_dir)
            policy_path = path_reference(policy_dir, project_root)
            context = {
                "run_id": run_id,
                "iteration": iteration,
                "training_seed": settings["seed"],
                "num_players": num_players,
                "learner_name": focus_agent,
                "learner_policy_id": learner_policy_id,
                "wonder_selection": wonder_selection,
                "experiment": settings["name"],
                "output": settings["output"],
                "settings": settings,
                "evaluation_mode": EVALUATION_MODE,
            }
            (policy_dir / "evaluation_context.json").write_text(
                json.dumps(context, indent=2), encoding="utf-8",
            )
            recording = None
            if evaluation["record_games"]:
                recording = {
                    "replay_dir": str(replays_dir / f"iteration_{iteration:06d}"),
                    "max_games": evaluation["record_games"],
                    "latest_replay_path": str(paths["latest_replay_path"]),
                    "run_id": run_id,
                    "training_seed": settings["seed"],
                    "replay_metadata": {
                        "policy": "ppo",
                        "iteration": iteration,
                        "policy_path": policy_path,
                        "evaluation_mode": EVALUATION_MODE,
                        "experiment": settings["name"],
                    },
                }
            summary, game_rows = evaluate_agent(
                agent, seeds, num_players=num_players, learner_name=focus_agent,
                wonder_selection=wonder_selection, progress_every=50,
                recording=recording,
                opponent_policies=evaluation_opponents,
                policy_ids=evaluation_policy_ids,
            )
            write_csv_rows(results_dir / "evaluation.csv", [{
                "policy": "ppo", "iteration": iteration,
                "sampled_env_steps": sampled_steps, **summary,
            }])
            write_csv_rows(results_dir / "evaluation_games.csv", [
                {"policy": "ppo", "iteration": iteration, **row}
                for row in game_rows
            ])
            print(
                f"Evaluation {iteration}: credit={summary['mean_win_credit']:.3f}, "
                f"outright wins={summary['win_rate']:.1%}, "
                f"ties={summary['tie_rate']:.1%}, VP={summary['mean_score']:.1f}",
                flush=True,
            )
            if recording is not None:
                print(f"Evaluation replays: {recording['replay_dir']}", flush=True)
            policy_record = {**context, "policy_path": policy_path}
            if summary["mean_win_credit"] > best_credit:
                best_credit = summary["mean_win_credit"]
                (run_dir / "best_policy.json").write_text(json.dumps({
                    **policy_record, "mean_win_credit": best_credit,
                }, indent=2), encoding="utf-8")
            (run_dir / "latest_policy.json").write_text(
                json.dumps(policy_record, indent=2), encoding="utf-8",
            )

        evaluate_snapshot(0, 0)
        for iteration in range(1, training["iterations"] + 1):
            results = algorithm.train()
            runners = results.get("env_runners", {})
            learner = results.get("learners", {}).get(learner_policy_id, {})
            sampled_steps = results.get("num_env_steps_sampled_lifetime", 0)
            write_csv_rows(results_dir / "training.csv", [{
                "iteration": iteration,
                "sampled_env_steps": sampled_steps,
                "completed_training_games": runners.get("num_episodes_lifetime"),
                "training_reward": runners.get("module_episode_returns_mean", {}).get(learner_policy_id),
                "policy_loss": learner.get("policy_loss"),
                "value_loss": learner.get("vf_loss"),
                "entropy": learner.get("entropy"),
                "kl": learner.get("mean_kl_loss"),
                "iteration_seconds": results.get("time_this_iter_s"),
            }])
            print(
                f"Train {iteration}/{training['iterations']}: "
                f"steps={int(sampled_steps)}, policy_loss={learner.get('policy_loss')}, "
                f"value_loss={learner.get('vf_loss')}", flush=True,
            )
            is_final = iteration == training["iterations"]
            if iteration % training["checkpoint_every"] == 0 or is_final:
                checkpoint_dir = run_dir / "checkpoints" / f"iteration_{iteration:06d}"
                algorithm.save_to_path(checkpoint_dir, filesystem=LocalFileSystem())
            if iteration % evaluation["every"] == 0 or is_final:
                evaluate_snapshot(iteration, sampled_steps)

        print(f"\nFinished. Metrics: {results_dir}", flush=True)
        print(f"Best monitored policy: {run_dir / 'best_policy.json'}", flush=True)
        return paths
    finally:
        try:
            if algorithm is not None:
                algorithm.stop()
        finally:
            ray.shutdown()


if __name__ == "__main__":
    main(settings=EXPERIMENT)