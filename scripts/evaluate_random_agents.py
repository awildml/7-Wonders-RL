"""Evaluate the existing random-game runner and save CSVs to configured folders."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pstdev

from configs.ppo_config import EXPERIMENT, get_run_paths
from scripts.play_random_rl_game import play_random_game


def main(num_games=100, first_seed=10000, *, settings=None, project_root=None):
    if type(num_games) is not int or num_games < 1:
        raise ValueError("num_games must be a positive integer")
    if type(first_seed) is not int or first_seed < 0:
        raise ValueError("first_seed must be a non-negative integer")
    settings = EXPERIMENT if settings is None else settings
    project_root = (
        Path(project_root).resolve()
        if project_root is not None else Path(__file__).resolve().parents[1]
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"random_baseline_seed{first_seed}_{timestamp}"
    paths = get_run_paths(settings, run_id, project_root)
    output_dir = paths["results_dir"]
    output_dir.mkdir(parents=True, exist_ok=False)

    rows = []
    for game_number in range(num_games):
        seed = first_seed + game_number
        try:
            results = play_random_game(seed=seed, verbose=False)
        except Exception as error:
            raise RuntimeError(f"Random game failed with seed {seed}") from error
        for agent, result in results.items():
            rows.append({
                "seed": seed,
                "agent": agent,
                "score": result["score"],
                "reward": result["reward"],
            })
        completed = game_number + 1
        if completed % 10 == 0 or completed == num_games:
            print(f"completed {completed}/{num_games} games")

    output_path = output_dir / "random_baseline.csv"
    with output_path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file, fieldnames=["seed", "agent", "score", "reward"],
        )
        writer.writeheader()
        writer.writerows(rows)
    print("\nRandom-agent results:")
    for agent in sorted({row["agent"] for row in rows}):
        scores = [row["score"] for row in rows if row["agent"] == agent]
        print(
            f"{agent}: mean={fmean(scores):.2f} VP, SD={pstdev(scores):.2f}, "
            f"range={min(scores)} to {max(scores)}"
        )
    print(f"\nSaved results to {output_path}")
    return output_path


if __name__ == "__main__":
    main(settings=EXPERIMENT)
