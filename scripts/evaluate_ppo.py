"""Evaluate a fixed policy against configured opponents, with optional replays."""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from agents.ppo_policy import PPOAgent
from agents.random_agent import RandomAgent
from configs.ppo_config import get_output_roots


EVALUATION_MODE = "greedy PPO players; seeded random players"


SCORE_COLUMNS = {
    "military_vp": "red", "coins_vp": "coin", "wonder_vp": "wonder",
    "blue_vp": "blue", "yellow_vp": "yellow", "purple_vp": "purple",
    "science_vp": "green",
}


def write_csv_rows(path, rows):
    """Append a batch of rows, writing the header only once."""
    if not rows:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0])
    has_data = path.is_file() and path.stat().st_size > 0
    if has_data:
        with path.open(newline="", encoding="utf-8") as file:
            if next(csv.reader(file)) != fields:
                raise ValueError(f"CSV columns do not match the existing file: {path}")
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if not has_data:
            writer.writeheader()
        writer.writerows(rows)


def load_evaluation_opponents(settings, project_root, *, learner_name):
    """Load each frozen opponent policy once; share it between matching seats."""
    policy_ids = {
        f"player_{index}": player["policy"]
        for index, player in enumerate(settings["game"]["players"])
    }
    if learner_name not in policy_ids:
        raise ValueError(f"Unknown learner: {learner_name}")

    opponents = {}
    loaded_policies = {}
    for agent_name, policy_id in policy_ids.items():
        if agent_name == learner_name:
            continue
        policy = settings["policies"][policy_id]
        policy_type = policy["type"]
        if policy["trainable"]:
            raise ValueError(f"Opponent policy {policy_id} must be non-trainable")
        if policy_type == "random":
            continue
        if policy_type != "ppo":
            raise ValueError(f"Unsupported opponent type: {policy_type}")
        checkpoint = policy.get("checkpoint")
        if not checkpoint:
            raise ValueError(f"Frozen opponent {policy_id} needs a checkpoint")
        if policy_id not in loaded_policies:
            path = (
                Path(project_root) / Path(checkpoint).expanduser()
            ).resolve()
            if not path.is_dir():
                raise FileNotFoundError(f"Checkpoint folder not found: {path}")
            loaded_policies[policy_id] = PPOAgent.from_checkpoint(path)
        opponents[agent_name] = loaded_policies[policy_id]

    return opponents, policy_ids


def evaluate_agent(
    learner,
    seeds,
    *,
    num_players=3,
    learner_name="player_0",
    wonder_selection=None,
    env_factory=None,
    max_steps=500,
    progress_every=0,
    recording=None,
    opponent_policies=None,
    policy_ids=None,
):
    """Return summary metrics and per-player rows for complete evaluation games.

    Pass a frozen PPOAgent for the learner, or None for a random focal player.
    opponent_policies maps opponent agent names to fixed objects with act().
    Other seats use fresh seeded RandomAgents. Omitting both the learner and
    opponent overrides gives the all-random reference. PPOAgent acts greedily.
    A separate AEC environment never advances the training game. Optional
    recording saves the first few games; all seeds still contribute to scores.
    """
    seeds = [int(seed) for seed in seeds]
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("Evaluation requires a non-empty list of distinct seeds")
    if any(seed < 0 for seed in seeds):
        raise ValueError("Evaluation seeds must be non-negative")
    if env_factory is None:
        from rl_env.seven_wonders_env import SevenWondersAECEnv

        env_factory = SevenWondersAECEnv

    env = env_factory(num_players=num_players, wonder_selection=wonder_selection)
    if learner_name not in env.possible_agents:
        env.close()
        raise ValueError(f"Unknown learner: {learner_name}")
    rows = []
    margins = []
    recorder = None
    try:
        opponents = dict(opponent_policies or {})
        if learner_name in opponents:
            raise ValueError("Pass the learner through the learner argument")
        unknown = set(opponents) - set(env.possible_agents)
        if unknown:
            raise ValueError(f"Unknown opponent agents: {sorted(unknown)}")
        if any(not callable(getattr(policy, "act", None)) for policy in opponents.values()):
            raise TypeError("Each opponent policy must have an act() method")
        resolved_policy_ids = {
            agent: (
                "learner" if agent == learner_name and learner is not None
                else "frozen_opponent" if agent in opponents
                else "random"
            )
            for agent in env.possible_agents
        }
        if policy_ids is not None:
            unknown = set(policy_ids) - set(env.possible_agents)
            if unknown:
                raise ValueError(f"Unknown agents in policy_ids: {sorted(unknown)}")
            resolved_policy_ids.update(policy_ids)

        if recording is not None:
            from rl_env.replay_recorder import GameReplayWrapper

            options = dict(recording)
            options.setdefault("max_games", 5)
            options.setdefault("scores_csv", None)
            options.setdefault("run_id", "evaluation")
            options.setdefault("policy_ids", resolved_policy_ids)
            options["source"] = "evaluation"
            env = GameReplayWrapper(env, **options)
            recorder = env
        for game_index, seed in enumerate(seeds, start=1):
            env.reset(seed=seed)
            policies = {
                agent: RandomAgent(seed=seed * 100 + player_id + 1)
                for player_id, agent in enumerate(env.possible_agents)
            }
            policies.update(opponents)
            if learner is not None:
                policies[learner_name] = learner
            terminal_info = {}
            for _ in range(max_steps):
                if not env.agents:
                    break
                agent = env.agent_selection
                observation, _, terminated, truncated, info = env.last()
                if truncated:
                    raise RuntimeError("An evaluation game was truncated")
                if terminated:
                    terminal_info[agent] = dict(info)
                    env.step(None)
                else:
                    policy = policies[agent]
                    action = policy.act(observation)
                    if observation["action_mask"][action] != 1:
                        raise ValueError(f"Illegal evaluation action for {agent}")
                    env.step(action)

            if env.agents or len(terminal_info) != num_players:
                raise RuntimeError(f"Evaluation game {seed} did not finish within {max_steps} steps")
            winner_count = sum(bool(info["winner"]) for info in terminal_info.values())
            if winner_count < 1:
                raise RuntimeError("The completed evaluation game has no winner")

            learner_score = float(terminal_info[learner_name]["final_score"])
            opponent_scores = [
                float(info["final_score"])
                for agent, info in terminal_info.items() if agent != learner_name
            ]
            margins.append(learner_score - float(np.mean(opponent_scores)))
            for agent in env.possible_agents:
                player_id = env.agent_name_mapping[agent]
                info = terminal_info[agent]
                winner = bool(info["winner"])
                row = {
                    "seed": seed,
                    "player_id": player_id,
                    "agent_id": agent,
                    "policy_id": resolved_policy_ids[agent],
                    "wonder_name": env.game_state.players[player_id]["wonder"]["name"],
                    "total_score": float(info["final_score"]),
                    "winner": winner,
                    "outright_win": winner and winner_count == 1,
                    "tied_win": winner and winner_count > 1,
                    "win_credit": 1.0 / winner_count if winner else 0.0,
                    "replay_file": (
                        recorder.last_replay_path.as_posix()
                        if recorder is not None and recorder.last_replay_path is not None else ""
                    ),
                }
                row.update({
                    column: float(info["score_breakdown"].get(key, 0))
                    for column, key in SCORE_COLUMNS.items()
                })
                if not np.isfinite(row["total_score"]) or not np.isfinite(row["win_credit"]):
                    raise ValueError("Non-finite evaluation score or reward")
                rows.append(row)
            if progress_every and game_index % progress_every == 0:
                print(f"  Evaluation games: {game_index}/{len(seeds)}", flush=True)
    finally:
        env.close()

    learner_rows = [row for row in rows if row["agent_id"] == learner_name]
    wins = sum(row["outright_win"] for row in learner_rows)
    ties = sum(row["tied_win"] for row in learner_rows)
    scores = [row["total_score"] for row in learner_rows]
    summary = {
        "games": len(seeds),
        "outright_wins": wins,
        "tied_wins": ties,
        "losses": len(seeds) - wins - ties,
        "win_rate": wins / len(seeds),
        "tie_rate": ties / len(seeds),
        "mean_win_credit": float(np.mean([row["win_credit"] for row in learner_rows])),
        "mean_score": float(np.mean(scores)),
        "score_std": float(np.std(scores)),
        "mean_score_margin": float(np.mean(margins)),
    }
    return summary, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True, help="Path to an inference-policy checkpoint")
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--seed-start", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--record-eval-games", type=int, default=5,
                        help="Save the first N evaluation games as replays; 0 disables recording")
    args = parser.parse_args()
    if args.games < 1 or args.seed_start < 0 or args.record_eval_games < 0:
        parser.error("games must be positive; seed-start and record-eval-games must be non-negative")

    policy_path = args.policy.resolve()
    context = json.loads((policy_path / "evaluation_context.json").read_text(encoding="utf-8"))
    project_root = Path(__file__).resolve().parents[1]
    output = context.get("output", {
        "runs_root": "runs",
        "results_root": "results",
        "replays_root": "replays",
    })

    # These are the folders saved with the policy being evaluated.
    # Changing the current EXPERIMENT must not redirect an older experiment.
    roots = get_output_roots({"output": output}, project_root)
    experiment = context.get("experiment", "")
    results_base = roots["results_root"] / experiment / context["run_id"]
    replays_base = roots["replays_root"] / experiment / context["run_id"]

    if args.output is None:
        args.output = (
            results_base
            / f"heldout_{context['iteration']:06d}_{args.seed_start}"
        )
    # Fail before playing if the requested output folder already exists.
    args.output.mkdir(parents=True, exist_ok=False)
    recording = None
    if args.record_eval_games:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        replay_dir = (
            replays_base
            / f"heldout_{context['iteration']:06d}_{args.seed_start}_{stamp}"
        )
        recording = {
            "replay_dir": str(replay_dir),
            "max_games": args.record_eval_games,
            "latest_replay_path": str(roots["replays_root"] / "last_game.json"),
            "run_id": context["run_id"],
            "replay_metadata": {"policy": "ppo", "iteration": context["iteration"],
                                "policy_path": str(policy_path), "evaluation_mode": EVALUATION_MODE},
        }
    agent = PPOAgent.from_checkpoint(policy_path)
    opponent_policies = None
    policy_ids = None
    saved_settings = context.get("settings")
    if saved_settings is not None:
        opponent_policies, policy_ids = load_evaluation_opponents(
            saved_settings, project_root, learner_name=context["learner_name"],
        )
    summary, rows = evaluate_agent(
        agent, range(args.seed_start, args.seed_start + args.games),
        num_players=context["num_players"],
        learner_name=context["learner_name"],
        wonder_selection=context["wonder_selection"],
        progress_every=50,
        recording=recording,
        opponent_policies=opponent_policies,
        policy_ids=policy_ids,
    )
    write_csv_rows(args.output / "games.csv", rows)
    write_csv_rows(args.output / "summary.csv", [summary])
    print(json.dumps(summary, indent=2))
    print(f"Results: {args.output.resolve()}")
    if recording is not None:
        print(f"Replays: {recording['replay_dir']}")


if __name__ == "__main__":
    main()
