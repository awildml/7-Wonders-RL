from game_env.scoring import score 
from rl_env.seven_wonders_env import SevenWondersAECEnv
from agents.random_agent import RandomAgent

def play_random_game(seed=42, verbose=True): 
    env = SevenWondersAECEnv(num_players=3) 

    try:
        env.reset(seed=seed)

        policies = {} 

        for player_id, agent_name in enumerate(env.possible_agents): 
            agent_seed = None if seed is None else seed + player_id 

            policies[agent_name] = RandomAgent(seed=agent_seed) 

        episode_rewards = {
            agent: 0.0
            for agent in env.possible_agents
        }

        decisions = 0 

        if verbose:
            print(f"3-player random game | seed {seed}") 

        for agent in env.agent_iter(max_iter=500): 
            observation, reward, terminated, truncated, _ = env.last() 

            episode_rewards[agent] += float(reward) 

            if terminated or truncated: 
                env.step(None) 
                continue 

            action_id = policies[agent].act(observation) 

            if verbose: 
                action = env.decode_action(agent, action_id) 
                state = env.game_state 

                print(
                    f"\nAge {state.age}, round {state.round_number}, "
                    f"phase {state.phase}"
                )
                print(f"  {agent}: {action}")

            env.step(action_id)
            decisions += 1

        if env.agents:
            raise RuntimeError("Game did not finish within 500 AEC steps") 
        if not env.game_state.game_over: 
            raise RuntimeError("All agents removed before the game finished")

        results = {} 

        for agent in env.possible_agents: 
            player_id = env.agent_name_mapping[agent]
            breakdown, total = score(env.game_state, player_id) 

            results[agent] = {
                "score": total, 
                "reward": episode_rewards[agent], 
                "breakdown": breakdown, 
            }

        if verbose: 
            print(f"\nGame finished after {decisions} decisions")

            for agent, result in results.items():
                print(
                    f"\n{agent}: "
                    f"{result['score']} VP, "
                    f"episode reward {result['reward']:.3f}"
                )
                print(f"  Breakdown: {result['breakdown']}")

        return results

    finally:
        env.close()

if __name__ == "__main__":
    play_random_game(seed=42)