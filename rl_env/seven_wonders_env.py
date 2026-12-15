import numpy as np 
from gymnasium import spaces 

from pettingzoo import AECEnv
from game_env.game import (
    create_game, 
    submit_action,
    resolve_round,
    submit_wonder_choice
)
from game_env.observations import get_observation
from game_env.constants import (
    COLOURS,
    NORMAL, 
    DISCARD_BUILD, 
    LAST_CARD,
) 

from game_env.data import load_cards, load_wonders
from game_env.scoring import (
    score, 
    get_winners,
)

from .observation_encoding import(
    build_card_index, 
    build_wonder_index, 
    encode_observation,
    MAX_HAND_CARDS,
    HAND_DETAIL_SIZE,
    WONDER_DETAIL_SIZE,
) 

from .action_encoding import(
    build_legal_action_lookup,
    build_action_mask,
    build_action_catalogue,
    get_max_trade_cost,
)

from .rewards import (
    SUPPORTED_REWARD_MODES,
    calculate_terminal_reward,
)

class SevenWondersAECEnv(AECEnv): 
    metadata = {
        "name": "seven_wonders_v0", 
        "render_modes": [],
    }

    def __init__(self, num_players=3, wonder_selection=None, *, reward=None): 
        super().__init__()

        self.reward_config = (
            {"mode": "win"} if reward is None else dict(reward)
        )

        if self.reward_config.get("mode") not in SUPPORTED_REWARD_MODES:
            raise ValueError(
                f"Unsupported reward configuration: {self.reward_config}"
            )
        if type(num_players) is not int or not 3 <= num_players <= 7:
            raise ValueError("num_players must be an integer from 3 to 7")

        self.num_players = num_players
        self.wonder_selection = wonder_selection

        self.possible_agents = [
            f"player_{player_id}"
            for player_id in range(num_players)
        ]

        self.agent_name_mapping = {
            agent: player_id 
            for player_id, agent in enumerate(self.possible_agents)
        }

        self.render_mode = None 
        self.game_state = None 

        self.card_index = build_card_index(load_cards()) 
        self.wonder_index = build_wonder_index(load_wonders()) 

        card_count = len(self.card_index)
        wonder_count = len(self.wonder_index) 
        
        self.feature_size = (
            5
            + (6 + len(COLOURS)) * self.num_players

            # Hand identities and printed costs / chain flags.
            + MAX_HAND_CARDS * card_count
            + MAX_HAND_CARDS * HAND_DETAIL_SIZE

            # Public constructed cards.
            + self.num_players * card_count

            # Public Wonder identities and details.
            + self.num_players * wonder_count
            + self.num_players * WONDER_DETAIL_SIZE

            # Discard count and visible discard options.
            + 1
            + card_count
        )

        max_trade_cost = get_max_trade_cost(load_cards(), load_wonders()) 

        self.action_catalogue = build_action_catalogue(self.card_index, max_trade_cost) 
        self.action_index = {
            template: action_id 
            for action_id, template in enumerate(self.action_catalogue)
        }

        self.action_count = len(self.action_catalogue) 

        self._action_spaces = {
            agent: spaces.Discrete(self.action_count) 
            for agent in self.possible_agents
        }

        self._observation_spaces = {
            agent: spaces.Dict({ 
                "observation": spaces.Box(
                    low=-1.0, 
                    high=np.inf,
                    shape=(self.feature_size,), 
                    dtype=np.float32,
                ),
                "action_mask": spaces.MultiBinary(self.action_count) 
            })
            for agent in self.possible_agents
        }

    def reset(self, seed=None, options=None): 
        self.game_state = create_game(
            self.num_players,
            seed=seed, 
            wonder_selection=self.wonder_selection
        )

        self.agents = self.possible_agents.copy() 
        for player_id, agent in enumerate(self.agents): 
            action_seed = None if seed is None else seed + player_id 
            self._action_spaces[agent].seed(action_seed) 
        self.rewards = {agent: 0 for agent in self.agents}
        self._cumulative_rewards = {agent: 0 for agent in self.agents}

        self.terminations = {agent: False for agent in self.agents}
        self.truncations = {agent: False for agent in self.agents} 

        self.infos = {agent: {} for agent in self.agents }
        self.agent_selection = self.agents[0] 

        self._skip_agent_selection = None 

    def raw_observation(self, agent): 
        '''
        Observation using game environment. Returns readable observation 
        '''
        if self.game_state is None: 
            raise RuntimeError("Call reset() before requesting an observation") 
        if agent not in self.agent_name_mapping: 
            raise ValueError(f"Unknown agent: {agent}") 
        player_id = self.agent_name_mapping[agent]
        return get_observation(self.game_state, player_id)
        

    def observe(self, agent): 
        '''
        Returns encoded observation 
        '''
        raw = self.raw_observation(agent) 

        legal_lookup = build_legal_action_lookup(raw, self.action_index) 

        return {
            "observation": encode_observation(
                raw, 
                self.card_index, 
                self.wonder_index,
            ), 
            "action_mask": build_action_mask(
                self.action_count, 
                legal_lookup, 
            ),
        }

    def observation_space(self, agent): 
        if agent not in self._observation_spaces: 
            raise ValueError(f"Unknown agent: {agent}")

        return self._observation_spaces[agent] 

    def action_space(self, agent): 
        if agent not in self._action_spaces: 
            raise ValueError(f"Unknown agent: {agent}") 

        return self._action_spaces[agent] 

    def decode_action(self, agent, action_id): 
        '''
        Decode agent action into readable text. 
        '''
        raw = self.raw_observation(agent) 

        if (
            isinstance(action_id, (bool, np.bool_)) 
            or not self.action_space(agent).contains(action_id) 
        ): 
            raise ValueError(f"Invalid action ID: {action_id}")

        legal_lookup = build_legal_action_lookup(
            raw, 
            self.action_index,
        )

        action_id = int(action_id) 

        if action_id not in legal_lookup: 
            raise ValueError(
                f"Action {action_id} is not currently legal for {agent}"
            )

        return legal_lookup[action_id] 

    def _assign_terminal_rewards(self):
        winners = get_winners(self.game_state)
        shared_credit = 1.0 / len(winners)

        score_results = {
            player_id: score(self.game_state, player_id)
            for player_id in range(self.num_players)
        }

        for agent in self.agents:
            player_id = self.agent_name_mapping[agent]
            is_winner = player_id in winners
            win_credit = shared_credit if is_winner else 0.0

            breakdown, total = score_results[player_id]

            opponent_scores = [
                result[1]
                for other_id, result in score_results.items()
                if other_id != player_id
            ]

            self.rewards[agent] = calculate_terminal_reward(
                self.reward_config,
                final_score=total,
                win_credit=win_credit,
                opponent_scores=opponent_scores,
            )

            self.infos[agent].update({
                "final_score": total,
                "score_breakdown": breakdown,
                "winner": is_winner,
                "win_credit": win_credit,
            })

    def _select_next_agent(self): 
        if self.game_state.phase == NORMAL: 
            for agent in self.agents: 
                player_id = self.agent_name_mapping[agent] 

                if player_id not in self.game_state.pending_actions: 
                    self.agent_selection = agent 
                    return 

            raise RuntimeError("No player is waiting to submit a normal action") 

        if self.game_state.phase in (DISCARD_BUILD, LAST_CARD): 
            player_id = self.game_state.pending_wonder_choice["player_id"] 
            self.agent_selection = self.possible_agents[player_id] 
            return 

        raise RuntimeError(f"Unexpected game phase: {self.game_state.phase}")
    
    def step(self, action):
        if self.game_state is None: 
            raise RuntimeError("Call reset() before step()") 
        if not self.agents: 
            raise RuntimeError("Episode finished, call reset()")

        agent = self.agent_selection 

        if self.terminations[agent] or self.truncations[agent]: 
            self._was_dead_step(action)
            return 

        engine_action = self.decode_action(agent, action) 
        player_id = self.agent_name_mapping[agent] 

        self._cumulative_rewards[agent] = 0 
        self._clear_rewards() 

        if self.game_state.phase == NORMAL: 
            accepted = submit_action(
                self.game_state, 
                player_id,
                engine_action,
            )

            if not accepted: 
                raise RuntimeError("Engine rejected a decoded normal action") 

            if len(self.game_state.pending_actions) == self.num_players: 
                if not resolve_round(self.game_state): 
                    raise RuntimeError("Completed round did not resolve")

        elif self.game_state.phase in (DISCARD_BUILD, LAST_CARD): 
            accepted = submit_wonder_choice(
                self.game_state, 
                player_id, 
                engine_action,
            )

            if not accepted: 
                raise RuntimeError("Engine rejected a decoded Wonder action") 

        else: 
            raise RuntimeError(f"Unexpected game phase: {self.game_state.phase}") 

        if self.game_state.game_over: 
            self._assign_terminal_rewards() 

            for active_agent in self.agents: 
                self.terminations[active_agent] = True 

            self._deads_step_first() 

        else: 
            self._select_next_agent() 

        self._accumulate_rewards() 

