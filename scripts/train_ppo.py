"""Train PPO; save a few evaluation replays while keeping training recording off."""

import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import ray
import torch
from pyarrow.fs import LocalFileSystem

from agents.ppo_policy import PPOAgent
from configs.ppo_config import build_ppo_config
from scripts.evaluate_ppo import evaluate_agent, write_csv_rows


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--eval-every", type=int, default=10)
    parser.add_argument("--eval-games", type=int, default=200)
    parser.add_argument("--record-eval-games", type=int, default=5,
                        help="Replays saved at each PPO evaluation; 0 disables recording")
    parser.add_argument("--eval-seed-start", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num-players", type=int, default=3)
    parser.add_argument("--gpus", type=int, choices=(0, 1), default=1)
    args = parser.parse_args(argv)
    if min(args.iterations, args.eval_every, args.eval_games) < 1:
        parser.error("iterations, eval-every, and eval-games must be positive")
    if args.eval_seed_start < 0 or args.seed < 0:
        parser.error("Seeds must be non-negative")
    if args.record_eval_games < 0:
        parser.error("record-eval-games must be non-negative")
    if not 3 <= args.num_players <= 7:
        parser.error("num-players must be from 3 to 7")
    if args.eval_seed_start <= args.seed < args.eval_seed_start + args.eval_games:
        parser.error("The training seed must not be in the evaluation seed range")
    return args


def main(argv=None, *, project_root=None, wonder_selection=None, experiment=""):
    args = parse_args(argv)
    if args.gpus and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable. Use a CUDA-enabled environment or pass --gpus 0.")

    project_root = (
        Path(project_root).resolve()
        if project_root is not None else Path(__file__).resolve().parents[1]
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"ppo_seed{args.seed}_{timestamp}"

    run_dir = project_root / "runs" / run_id
    results_dir = project_root / "results" / experiment / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    results_dir.mkdir(parents=True, exist_ok=False)
    seeds = list(range(args.eval_seed_start, args.eval_seed_start + args.eval_games))
    manifest = {
        "run_id": run_id,
        "arguments": vars(args),
        "python_version": platform.python_version(),
        "ray_version": ray.__version__,
        "torch_version": torch.__version__,
        "evaluation_seeds": seeds,
        "evaluation_mode": "greedy frozen learner, seeded random opponents",
        "training_replay_recording": False,
        "evaluation_replay_games_per_checkpoint": args.record_eval_games,
        "experiment": experiment 
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Run: {run_id}", flush=True)
    print(f"Checkpoints: {run_dir}", flush=True)
    print(f"CSV results: {results_dir}", flush=True)

    algorithm = None
    try:
        ray.init(include_dashboard=False)
        config = build_ppo_config(
            num_players=args.num_players, 
            wonder_selection=wonder_selection, 
            seed=args.seed)
        
        # Explicitly turn off the opt-in recorder from the previous update.
        config.environment(env_config={**config.env_config, "recording": None})
        config.learners(num_gpus_per_learner=args.gpus)
        wonder_selection = config.env_config.get("wonder_selection")
        algorithm = config.build_algo()

        # Reference point on exactly the same seeds/opponents as all PPO snapshots.
        print("\nEvaluating the all-random reference...", flush=True)
        baseline, baseline_rows = evaluate_agent(
            None, seeds, num_players=args.num_players,
            wonder_selection=wonder_selection, progress_every=50,
        )
        write_csv_rows(results_dir / "evaluation.csv", [{
            "policy": "random_reference", "iteration": 0, "sampled_env_steps": 0,
            **baseline,
        }])
        write_csv_rows(results_dir / "evaluation_games.csv", [
            {"policy": "random_reference", "iteration": 0, **row} for row in baseline_rows
        ])
        print(f"Random reference: credit={baseline['mean_win_credit']:.3f}, VP={baseline['mean_score']:.1f}", flush=True)

        best_credit = -1.0

        def evaluate_snapshot(iteration, sampled_steps):
            nonlocal best_credit
            print(f"\nEvaluating frozen PPO weights at iteration {iteration}...", flush=True)
            agent = PPOAgent.from_module(algorithm.get_module("learner"))
            policy_dir = run_dir / "policies" / f"iteration_{iteration:06d}"
            agent.save(policy_dir)
            context = {
                "run_id": run_id, "iteration": iteration,
                "training_seed": args.seed,
                "num_players": args.num_players, "learner_name": "player_0",
                "wonder_selection": wonder_selection,
            }
            (policy_dir / "evaluation_context.json").write_text(
                json.dumps(context, indent=2), encoding="utf-8",
            )
            recording = None
            if args.record_eval_games:
                replay_dir = project_root / "replays" / experiment / run_id / f"iteration_{iteration:06d}"
                recording = {
                    "replay_dir": str(replay_dir),
                    "max_games": args.record_eval_games,
                    "latest_replay_path": str(project_root / "replays" / "last_game.json"),
                    "run_id": run_id,
                    "training_seed": args.seed,
                    "replay_metadata": {
                        "policy": "ppo", "iteration": iteration,
                        "policy_path": policy_dir.relative_to(project_root).as_posix(),
                        "evaluation_mode": "greedy",
                    },
                }
            summary, game_rows = evaluate_agent(
                agent, seeds, num_players=args.num_players,
                wonder_selection=wonder_selection, progress_every=50,
                recording=recording,
            )
            write_csv_rows(results_dir / "evaluation.csv", [{
                "policy": "ppo", "iteration": iteration,
                "sampled_env_steps": sampled_steps, **summary,
            }])
            write_csv_rows(results_dir / "evaluation_games.csv", [
                {"policy": "ppo", "iteration": iteration, **row} for row in game_rows
            ])
            print(
                f"Evaluation {iteration}: credit={summary['mean_win_credit']:.3f}, "
                f"outright wins={summary['win_rate']:.1%}, "
                f"ties={summary['tie_rate']:.1%}, VP={summary['mean_score']:.1f}",
                flush=True,
            )
            if recording is not None:
                print(f"Evaluation replays: {recording['replay_dir']}", flush=True)
            if summary["mean_win_credit"] > best_credit:
                best_credit = summary["mean_win_credit"]
                (run_dir / "best_policy.json").write_text(json.dumps({
                    **context, "mean_win_credit": best_credit,
                    "policy_path": policy_dir.relative_to(project_root).as_posix(),
                }, indent=2), encoding="utf-8")
            (run_dir / "latest_policy.json").write_text(json.dumps({
                **context, "policy_path": policy_dir.relative_to(project_root).as_posix(),
            }, indent=2), encoding="utf-8")

        # An untrained PPO snapshot gives the start of the learning curve.
        evaluate_snapshot(0, 0)
        for iteration in range(1, args.iterations + 1):
            results = algorithm.train()
            runners = results.get("env_runners", {})
            learner = results.get("learners", {}).get("learner", {})
            sampled_steps = results.get("num_env_steps_sampled_lifetime", 0)
            row = {
                "iteration": iteration,
                "sampled_env_steps": sampled_steps,
                "completed_training_games": runners.get("num_episodes_lifetime"),
                "training_win_credit": runners.get("module_episode_returns_mean", {}).get("learner"),
                "policy_loss": learner.get("policy_loss"),
                "value_loss": learner.get("vf_loss"),
                "entropy": learner.get("entropy"),
                "kl": learner.get("mean_kl_loss"),
                "iteration_seconds": results.get("time_this_iter_s"),
            }
            write_csv_rows(results_dir / "training.csv", [row])
            print(
                f"Train {iteration}/{args.iterations}: steps={int(sampled_steps)}, "
                f"policy_loss={learner.get('policy_loss')}, value_loss={learner.get('vf_loss')}",
                flush=True,
            )
            if iteration % args.eval_every == 0 or iteration == args.iterations:
                checkpoint_dir = run_dir / "checkpoints" / f"iteration_{iteration:06d}"
                algorithm.save_to_path(checkpoint_dir, filesystem=LocalFileSystem())
                evaluate_snapshot(iteration, sampled_steps)

        print(f"\nFinished. Metrics: {results_dir}", flush=True)
        print(f"Best monitored policy: {run_dir / 'best_policy.json'}", flush=True)
    finally:
        try:
            if algorithm is not None:
                algorithm.stop()
        finally:
            ray.shutdown()


if __name__ == "__main__":
    main(
        wonder_selection=[
            ("Babylon", "A"), 
            None, 
            None, 
        ],
        experiment="babylon_a", 
    )
