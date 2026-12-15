# Seven Wonders Reinforcement Learning

I'm building a reinforcement learning agent to play **7 Wonders**. I started with the game rules in Python, added a viewer to watch games, and am now experimenting with training agents using PPO.

I'm interested in whether an agent can learn to plan ahead: collecting useful resources, building Wonder stages, trading with neighbours, and choosing cards that work well together.

## What's working

- A game engine for 3–7 players, including drafting, trading, construction chains, Wonder abilities, and scoring.
- A PettingZoo environment connected to Ray RLlib for training.
- Random agents and PPO agents, with action masks to select legal moves.
- Training against random opponents or frozen copies of previously trained agents.
- CSV results and saved game replays.
- A Streamlit viewer showing cards, Wonder boards, actions, military tokens, and final scores.

## Project folders

| Folder | What's inside |
|---|---|
| `game_env/` | Game rules, state, scoring, and card/Wonder data. |
| `rl_env/` | The RL environment, observation and action encoding, and reward calculations. |
| `agents/` | Random and PPO agents. |
| `configs/` | Experiment settings. |
| `scripts/` | Scripts to play games, train agents, and evaluate policies. |
| `viewer/` | The Streamlit replay viewer and image assets. |

Training creates three output folders: `runs/` for checkpoints and saved policies, `results/` for CSV files, and `replays/` for recorded games. Each experiment has its own name and run ID.

## Getting started

Run commands from the project root.

Create and activate a virtual environment in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The requirements file includes the libraries for the game, training, and viewer.

In `configs/ppo_config.py`, use `0` for `training.num_gpus_per_learner` to train on the CPU, or `1` to use an available CUDA GPU. For GPU installation details, see the [PyTorch installation guide](https://pytorch.org/get-started/locally/).

## Play and view a game

Run a game with random agents:

```powershell
python -m scripts.play_random_rl_game
```

Open the viewer:

```powershell
python -m streamlit run viewer/app.py
```

The viewer lets you inspect an initial position or select a saved replay and step through the game. On the last frame, **Game scores** displays the final score breakdown.

## Training

Most settings are in the `EXPERIMENT` dictionary in `configs/ppo_config.py`. This is where I choose the players, Wonders, reward mode, network size, training schedule, and output folders.

Start a training run with:

```powershell
python -m scripts.train_ppo
```

My current workflow is to train one agent against two random opponents, then start another experiment against frozen copies of a trained policy. Only the learner updates during the second stage.

The script saves checkpoints, evaluates snapshots of the learner, and records a few evaluation games for the viewer. Saved policies need matching observation encoding and network settings.

To evaluate an exported policy separately:

```powershell
python -m scripts.evaluate_ppo --policy "runs/EXPERIMENT_NAME/RUN_ID/policies/iteration_000500" --games 200 --record-eval-games 5
```

Replace the example path with an actual saved policy directory.

## What I'm working on

I'm currently experimenting with the information given to the agent and how rewards affect its decisions. Recent changes include explicit card and Wonder construction costs, plus a reward mode with small score-gap bonuses and penalties alongside the main win reward.

I use win rates, scores, and replays to see how the agent is playing. The project is still a work in progress, and I'm learning and adjusting things as I go.

## Credits

This is an unofficial personal project based on **7 Wonders**. The original game and third-party artwork belong to their respective creators and rights holders.
