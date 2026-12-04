import csv
from pathlib import Path 
from statistics import fmean, pstdev 

from scripts.play_random_rl_game import play_random_game 

def main(num_games=100, first_seed=10000): 
    if num_games < 1: 
        raise ValueError("num_games must be positive") 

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

    output_dir = Path(__file__).resolve().parents[1] / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "random_baseline.csv" 

    with output_path.open(
        "w",
        newline = "", 
        encoding = "utf-8",
    ) as file: 
        writer = csv.DictWriter(
            file, 
            fieldnames=["seed", "agent", "score", "reward"], 
        )

        writer.writeheader()
        writer.writerows(rows) 

    print("\nRandom-agent results:") 

    for agent in sorted({row["agent"] for row in rows}): 
        scores = [
            row["score"]
            for row in rows
            if row["agent"] == agent 
        ]

        print(
            f"{agent}: mean={fmean(scores):.2f} VP, "
            f"SD={pstdev(scores):.2f}, "
            f"range={min(scores)} to {max(scores)}"
        )
    print(f"\nSaved results to {output_path}")


if __name__ == "__main__":
    main()