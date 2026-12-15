"""Record training or evaluation games without changing observations or rules."""

import csv
import json
from copy import deepcopy
from pathlib import Path

import numpy as np
from pettingzoo.utils.wrappers import BaseWrapper

from game_env.constants import DISCARD_BUILD, LAST_CARD, NORMAL
from game_env.recording import capture_snapshot


CSV_FIELDS = [
    "run_id", "game_number", "training_seed", "reset_seed", "player_id",
    "agent_id", "policy_id", "wonder_name", "winner", "win_credit",
    "total_score", "military_vp", "coins_vp", "wonder_vp", "blue_vp",
    "yellow_vp", "purple_vp", "science_vp", "normal_rounds", "extra_choices",
    "replay_file",
]


def _json_default(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Cannot encode {type(value).__name__} in a replay")


def describe_action(state, player_id, action):
    """Describe a decoded engine action before its card leaves the source pile."""
    player = state.players[player_id]
    kind = action["type"]
    cards = (
        state.discard_pile
        if kind == "construct_from_discard"
        else player["hand"]
    )
    card_id = action.get("card_id")
    card = next((card for card in cards if card["id"] == card_id), None)
    name = card["name"] if card is not None else str(card_id or "")

    if kind == "discard_card":
        return f"DISCARD {name}\nGain: 3 coins"
    if kind == "construct_card":
        choice = f"BUILD {name}"
    elif kind == "construct_from_discard":
        choice = f"BUILD {name} from discard pile"
    elif kind == "construct_wonder":
        stage = player["completed_stages"] + 1
        choice = f"WONDER stage {stage} using {name}"
    else:
        return kind.replace("_", " ").upper()

    right_id = (player_id + 1) % state.num_players
    left_id = (player_id - 1) % state.num_players
    payment = action.get("payment", {})
    labels = {"bank": "bank", "left": f"L/P{left_id}", "right": f"R/P{right_id}"}
    costs = [
        f"{label}({payment.get(side, 0)})"
        for side, label in labels.items()
        if payment.get(side, 0)
    ]
    return f"{choice}\nCost: {', '.join(costs) if costs else 'free'}"


class GameReplayWrapper(BaseWrapper):
    """Save completed rollouts as viewer-compatible JSON and per-player CSV rows.

    This is for the current single-local-environment training setup. Frames are
    kept across RLlib rollout-fragment boundaries and flushed only when the
    underlying game finishes. Normal choices are grouped into resolved rounds.
    max_games limits saved games across resets; None saves every game. A None
    scores_csv writes replays only, leaving evaluation CSVs to the evaluator.
    """

    def __init__(
        self,
        env,
        *,
        replay_dir,
        scores_csv=None,
        latest_replay_path=None,
        run_id="training",
        training_seed=None,
        policy_ids=None,
        max_games=None,
        source="training_rollout",
        replay_metadata=None,
    ):
        super().__init__(env)
        if max_games is not None and (type(max_games) is not int or max_games < 0):
            raise ValueError("max_games must be a non-negative integer or None")
        self.replay_dir = Path(replay_dir)
        self.scores_csv = Path(scores_csv) if scores_csv is not None else None
        self.latest_replay_path = (
            Path(latest_replay_path) if latest_replay_path is not None else None
        )
        self.run_id = run_id
        self.training_seed = training_seed
        self.policy_ids = dict(policy_ids or {})
        self.max_games = max_games
        self.replay_source = source
        self.replay_metadata = deepcopy(replay_metadata or {})
        self.last_replay_path = None
        self._recording_this_game = False
        self._completed_games = 0
        self._frames = []
        self._round_actions = []
        self._finished = False
        self._normal_rounds = 0
        self._extra_choices = 0
        self._reset_seed = None

    def reset(self, seed=None, options=None):
        result = self.env.reset(seed=seed, options=options)
        self._reset_seed = seed
        self._round_actions = []
        self._finished = False
        self._normal_rounds = 0
        self._extra_choices = 0
        self.last_replay_path = None
        self._recording_this_game = (
            self.max_games is None or self._completed_games < self.max_games
        )
        self._frames = (
            [capture_snapshot(self.env.game_state, "Initial position")]
            if self._recording_this_game else []
        )
        return result

    def step(self, action):
        if not self._recording_this_game:
            return self.env.step(action)
        # PettingZoo removes terminated agents with step(None). Those are not
        # gameplay decisions and must not create extra frames or CSV rows.
        if self.env.game_state is None or not self.env.agents:
            return self.env.step(action)
        agent = self.env.agent_selection
        if self.env.terminations[agent] or self.env.truncations[agent]:
            return self.env.step(action)

        state = self.env.game_state
        phase, age, round_number = state.phase, state.age, state.round_number
        player_id = self.env.agent_name_mapping[agent]
        engine_action = deepcopy(self.env.decode_action(agent, action))
        entry = {
            "player_id": player_id,
            "action": engine_action,
            "description": describe_action(state, player_id, engine_action),
        }
        finishes_round = (
            phase == NORMAL
            and len(state.pending_actions) == state.num_players - 1
        )

        # Advance the real environment first. Failed actions are never recorded.
        result = self.env.step(action)

        if phase == NORMAL:
            self._round_actions.append(entry)
            if finishes_round:
                self._normal_rounds += 1
                self._frames.append(capture_snapshot(
                    self.env.game_state,
                    f"Age {age}, round {round_number} resolved",
                    actions=self._round_actions,
                ))
                self._round_actions = []
        elif phase in (DISCARD_BUILD, LAST_CARD):
            self._extra_choices += 1
            reason = "discard-pile choice" if phase == DISCARD_BUILD else "last-card choice"
            self._frames.append(capture_snapshot(
                self.env.game_state,
                f"Age {age}, round {round_number}: Player {player_id} {reason}",
                actions=[entry],
            ))

        if self.env.game_state.game_over and not self._finished:
            self._save_completed_game()
            self._finished = True
        return result

    def _save_completed_game(self):
        winner_count = sum(
            bool(self.env.infos[agent]["winner"])
            for agent in self.env.possible_agents
        )
        game_number = self._completed_games + 1
        replay_path = self.replay_dir / f"game_{game_number:04d}.json"
        rows = []
        for agent in self.env.possible_agents:
            player_id = self.env.agent_name_mapping[agent]
            player = self.env.game_state.players[player_id]
            info = self.env.infos[agent]
            breakdown = info["score_breakdown"]
            rows.append({
                "run_id": self.run_id,
                "game_number": game_number,
                "training_seed": self.training_seed,
                "reset_seed": self._reset_seed,
                "player_id": player_id,
                "agent_id": agent,
                "policy_id": self.policy_ids.get(agent, agent),
                "wonder_name": player["wonder"]["name"],
                "winner": bool(info["winner"]),
                "win_credit": 1.0 / winner_count if info["winner"] else 0.0,
                "total_score": info["final_score"],
                "military_vp": breakdown.get("red", 0),
                "coins_vp": breakdown.get("coin", 0),
                "wonder_vp": breakdown.get("wonder", 0),
                "blue_vp": breakdown.get("blue", 0),
                "yellow_vp": breakdown.get("yellow", 0),
                "purple_vp": breakdown.get("purple", 0),
                "science_vp": breakdown.get("green", 0),
                "normal_rounds": self._normal_rounds,
                "extra_choices": self._extra_choices,
                "replay_file": replay_path.name,
            })

        replay = {
            "schema_version": 1,
            "run_id": self.run_id,
            "game_number": game_number,
            "source": self.replay_source,
            "metadata": self.replay_metadata,
            "seed": self._reset_seed,
            "training_seed": self.training_seed,
            "wonder_selection": self.env.wonder_selection,
            "normal_rounds": self._normal_rounds,
            "extra_choices": self._extra_choices,
            "scores": rows,
            "frames": self._frames,
        }
        text = json.dumps(
            replay, ensure_ascii=False, indent=2,
            default=_json_default, allow_nan=False,
        )

        self.replay_dir.mkdir(parents=True, exist_ok=True)
        # Refuse to overwrite an earlier completed game if a run folder is reused.
        with replay_path.open("x", encoding="utf-8") as file:
            file.write(text)

        if self.scores_csv is not None:
            self.scores_csv.parent.mkdir(parents=True, exist_ok=True)
            write_header = not self.scores_csv.exists() or self.scores_csv.stat().st_size == 0
            with self.scores_csv.open("a", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
                if write_header:
                    writer.writeheader()
                writer.writerows(rows)

        if self.latest_replay_path is not None:
            self.latest_replay_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = self.latest_replay_path.with_suffix(".json.tmp")
            temporary_path.write_text(text, encoding="utf-8")
            temporary_path.replace(self.latest_replay_path)

        self._completed_games = game_number
        self.last_replay_path = replay_path


# Preserve imports used by the earlier training recorder and its tests.
TrainingReplayWrapper = GameReplayWrapper
