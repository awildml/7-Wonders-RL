# Seven Wonders Reinforcement Learning

A Python implementation of **7 Wonders** for building and evaluating reinforcement learning agents. The project combines a game engine, a PettingZoo environment, masked PPO policies trained with Ray RLlib, and a Streamlit replay viewer.

The goal is to study how agents learn drafting, resource management, trading, and long-term scoring strategies. This is an independent project under active development.

## Features

- Base-game mechanics for 3–7 players, including card drafting, construction chains, resource trading, Wonder stages, military conflicts, and science scoring.
- Separate planning and action functions: planning generates legal choices without changing the game state; actions apply the selected choices.
- Simultaneous normal decisions, with additional decision phases for supported Wonder abilities.
- Player-specific observations and a fixed action catalogue with legal-action masks.
- Random agents, trainable PPO policies, and frozen PPO opponents.
- Configurable experiments, policy exports, training checkpoints, CSV metrics, and JSON replays.
- A graphical replay viewer with card images, Wonder boards, military tokens, action descriptions, and final scores.

## Project structure

| Location | Purpose |
|---|---|
| `game_env/` | Game rules, state, card and Wonder definitions, planning, actions, effects, scoring, and raw observations. |
| `rl_env/` | PettingZoo AEC environment, observation and action encoders, RLlib integration, and replay recording. |
| `agents/` | Random policies, masked PPO and random RLModules, and the exported PPO policy adapter. |
| `configs/ppo_config.py` | Experiment settings, output paths, policy assignments, and RLlib configuration. |
| `scripts/` | Game runners, training entry point, and evaluation scripts. |
| `viewer/` | Streamlit application and visual assets. |
| `tests/` | Game, encoding, policy, and environment tests. |
| `runs/` | Generated experiment manifests, training checkpoints, and exported policies. |
| `results/` | Generated training and evaluation CSV files. |
| `replays/` | Generated JSON game recordings for the viewer. |

Inside the engine, `planning.py` determines what a player can do, `actions.py` applies the mechanics, and `game.py` coordinates the round and Age transitions. `effects.py` handles card and Wonder effects, while `scoring.py` calculates score breakdowns.

## Installation

Run commands from the project root: the folder containing `game_env`, `rl_env`, and `scripts`.

Use a Python version supported by both Ray and PyTorch. Development has included Windows with Python 3.14 and an NVIDIA RTX 4070. This does not imply that every Python, operating-system, and GPU combination has been tested.

### Create a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

The commands below use `python` from the activated environment.

### Install dependencies

The RLlib integration was developed against **Ray 2.61.0** and uses its RLModule API. Start with that Ray version rather than assuming an arbitrary release is compatible.

```bash
python -m pip install --upgrade pip
python -m pip install "ray[rllib]==2.61.0" numpy gymnasium pettingzoo streamlit pandas pyarrow pydantic pytest
```

Install PyTorch using the command from the [official installation selector](https://pytorch.org/get-started/locally/) for your operating system and CPU or CUDA setup. For Ray installation details, see the [official Ray documentation](https://docs.ray.io/en/latest/ray-overview/installation.html).

Check whether PyTorch can use CUDA:

```bash
python -c "import torch; print('CUDA available:', torch.cuda.is_available())"
```

In `configs/ppo_config.py`, set `training.num_gpus_per_learner` to `0` for CPU training or `1` for training with an available CUDA GPU. The current training script checks CUDA availability when a GPU is requested.

Run manifests record Python, Ray, and PyTorch versions. Preserve the package versions from a successful run when reproducing its results.

## Run a game and open the viewer

Run the game-engine random-agent demo:

```bash
python -m scripts.play_random_game
```

Run random agents through the reinforcement learning environment:

```bash
python -m scripts.play_random_rl_game
```

Open the graphical viewer:

```bash
python -m streamlit run viewer/app.py
```

The viewer can display an initial game position or load a recorded game. Select a replay, move through the saved positions, and use **Game scores** on the final position to display the score table. Evaluation recordings are created by the training and evaluation workflows below.

Images are mapped through `viewer/assets/image_map.json`. Card images, Wonder boards, and military-token images are stored under `viewer/assets/`.

## Environment and agent interface

`SevenWondersAECEnv` presents the game through PettingZoo's Agent Environment Cycle interface. RLlib accesses it through `rl_env/rllib_env.py`.

Although the interface requests one agent's action at a time, normal choices are collected before the round is resolved. Other players do not receive unrevealed submissions. Sequential API calls therefore preserve the game's simultaneous normal decisions.

Wonder abilities that require an additional choice are handled in separate phases before normal play continues or the Age ends. A game has 18 normal rounds; these abilities can produce additional decisions.

### Observations

Each agent receives a dictionary containing:

| Key | Contents |
|---|---|
| `observation` | A flat `float32` feature vector. |
| `action_mask` | A binary vector marking currently legal action IDs. |

The raw observation includes the player's own hand and public information about every player: coins, military information, constructed cards, hand sizes, Wonder definitions, and completed stages. Wonder starting production, stage costs, and stage effects are public. Opponents' hands, buried-card identities, and unrevealed choices are excluded. Discard-card identities are exposed to the eligible player during a discard-build choice.

The observation encoding uses card and Wonder identities, public statistics, and visible discard information. The cost-feature extension adds:

- Printed coin and resource costs for the cards in the observing player's hand.
- A flag indicating whether each hand card has an already unlocked free construction chain.
- Starting production and stage costs for every player's Wonder, with padding for unused stage slots.

These features follow the resource order in `game_env/constants.py`. Raw stage effects are not yet represented as dedicated numerical effect features; Wonder identity still carries their association indirectly.

### Actions and masking

The engine represents actions as dictionaries describing the action type, card ID, and payment. The RL wrapper maps these to fixed integer action IDs. Different legal left/right payment plans can remain separate actions.

The action mask identifies legal choices for the current decision. PPO masks illegal logits before selecting an action. The random agents also select only legal actions.

Observation contents, feature order, card indexes, and action mappings are part of a policy's interface. A checkpoint must use compatible encoders and network architecture. Changing the observation length requires new compatible policies; matching array lengths alone does not guarantee matching feature meanings.

## Configure and train PPO

Edit the `EXPERIMENT` dictionary in `configs/ppo_config.py`. It controls the experiment name, seed, players, Wonders, policies, reward settings, model, PPO parameters, schedules, and output roots.

For a fresh learner against two random opponents, use these settings within the existing experiment configuration:

```python
EXPERIMENT["name"] = "random_win_observation_v2"

EXPERIMENT["game"]["players"] = [
    {"policy": "learner", "wonder": None},
    {"policy": "random", "wonder": None},
    {"policy": "random", "wonder": None},
]

EXPERIMENT["policies"] = {
    "learner": {"type": "ppo", "trainable": True},
    "random": {"type": "random", "trainable": False},
}

EXPERIMENT["reward"] = {"mode": "win"}
```

Remove any later assignment that adds a checkpoint back to the learner if you intend to start from scratch. A Wonder value of `None` requests random assignment; a value such as `("Babylon", "A")` fixes that seat's Wonder. City names must match `game_env/wonders.json`.

The current training workflow trains one learner against fixed opponents. Frozen PPO opponents are configured as non-trainable PPO policies with a compatible exported-policy `checkpoint` path. Multiple opponent seats can use the same policy. This is a fixed-opponent setup, rather than an automatic self-play league.

Common settings include:

| Setting | Meaning |
|---|---|
| `model.fcnet_hiddens` | Hidden-layer widths, such as `[64, 64]`. |
| `ppo.train_batch_size_per_learner` | Training batch target used by RLlib. |
| `ppo.minibatch_size` | Number of samples in each optimization minibatch. |
| `ppo.num_epochs` | Passes over each collected training batch. |
| `training.iterations` | Number of calls to `algorithm.train()`. |
| `training.checkpoint_every` | Interval for full algorithm checkpoints. |
| `evaluation.every` | Interval for evaluating frozen learner snapshots. |
| `evaluation.games` | Games used for each snapshot evaluation. |
| `evaluation.record_games` | Number of evaluation games saved as replays; `0` disables recording. |
| `output` | Root directories for runs, results, and replays. |

Start training:

```bash
python -m scripts.train_ppo
```

A training iteration collects experience and updates the learner. It is not a single game, and optimization epochs are not additional games. Training games are not recorded by default; selected evaluation games are recorded instead.

Before a long experiment, run the tests and a small training check with one iteration and a small evaluation set. Use a separate experiment name for this check.

## Evaluate a saved policy

Training evaluates the initial learner and later frozen snapshots on the configured evaluation seeds. A separate all-random reference is also recorded. When training against frozen PPO opponents, that all-random reference has a different opponent lineup and should be interpreted accordingly.

For a separate evaluation, point `--policy` at an exported policy directory under `policies/`, rather than at a full algorithm checkpoint or `best_policy.json`:

```bash
python -m scripts.evaluate_ppo --policy "runs/EXPERIMENT_NAME/RUN_ID/policies/iteration_000500" --games 1000 --seed-start 30000 --record-eval-games 5
```

Replace `EXPERIMENT_NAME`, `RUN_ID`, and the iteration with an existing export. The evaluator uses the saved evaluation context, including the opponent configuration. Referenced frozen-opponent checkpoints must still be available.

Use evaluation seeds that were not used for checkpoint selection when assessing generalization. Set `--record-eval-games 0` to skip replay recording, or use `--output` to choose a new results directory.

The current PPO evaluation adapter chooses the highest-logit legal action. PPO training samples actions with exploration enabled. Evaluation and training therefore use different action-selection behavior; the saved evaluation mode identifies this distinction.

Evaluation reports outright wins, tied wins, mean win credit, scores, and score margins. Win credit is `1` for a sole winner, `1 / number_of_winners` for a shared win, and `0` for a loss. Compare policies using the same opponents, Wonder setup, seed set, and action-selection mode.

## Outputs and checkpoints

Each run receives a unique ID. With the default output roots, artifacts are organized as follows:

| Path | Contents |
|---|---|
| `runs/<experiment>/<run_id>/manifest.json` | Experiment settings, package versions, evaluation seeds, and output paths. |
| `runs/<experiment>/<run_id>/checkpoints/` | Full RLlib algorithm checkpoints. |
| `runs/<experiment>/<run_id>/policies/` | Exported inference policies and their evaluation context. |
| `runs/<experiment>/<run_id>/best_policy.json` | Reference to the best monitored policy by mean win credit. |
| `runs/<experiment>/<run_id>/latest_policy.json` | Reference to the most recently evaluated policy. |
| `results/<experiment>/<run_id>/training.csv` | Training returns, losses, entropy, KL, and sampling counters. |
| `results/<experiment>/<run_id>/evaluation.csv` | Aggregate results for monitored evaluations. |
| `results/<experiment>/<run_id>/evaluation_games.csv` | Per-player, per-game evaluation results. |
| `replays/<experiment>/<run_id>/iteration_*/` | Selected evaluation-game recordings. |
| `replays/last_game.json` | Convenience copy of the most recently recorded game. |

Standalone evaluation creates a separate results directory containing `games.csv` and `summary.csv`, with a separate replay directory when recording is enabled.

An exported policy is sufficient for inference and compatible policy-weight initialization. Loading it as a warm start does not restore the full optimizer and training state. Full algorithm checkpoints serve a different purpose; the current training entry point does not provide a full-resume command.

Keep the matching code revision and encoders with saved weights. Renaming an experiment creates separate output folders but does not convert old policies to a new observation format.

## Tests

Run the test suite from the project root:

```bash
python -m pytest
```

Tests cover planning and payment options, state-changing actions, scoring, game flow, observation visibility, numerical encodings, action masks, policy modules, and environment integration.

When changing observations, update both the encoder and the environment's declared observation size. Verify padding, feature order, chain availability, unchanged source data, and observation-space membership before training.

## Experimental status

This is an experimental implementation, with work continuing on observation features, reward design, evaluation, and stronger agents. It does not claim optimal play or guaranteed improvement on every training iteration.

Use evaluation outcomes to assess progress. PPO policy loss can be negative and noisy; a decreasing loss alone is not evidence that an agent wins more often. Keep other settings fixed when comparing encodings, and assess selected policies on held-out games.

## Acknowledgements

This is an unofficial project based on **7 Wonders**. The original game and third-party card and Wonder artwork belong to their respective creators and rights holders. A source-code license should be specified separately from any permissions covering the visual assets.
