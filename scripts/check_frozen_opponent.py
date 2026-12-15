from pathlib import Path 

from agents.ppo_policy import PPOAgent
from rl_env.seven_wonders_env import SevenWondersAECEnv

PROJECT_ROOT = Path(__file__).resolve().parents[1] 

POLICY_PATH = (
    PROJECT_ROOT
    / "runs"
    / ""
    / ""
    / "policies"
    / "iteration_000100" 
)

def main(): 
    policy = PPOAgent.from_checkpoint(POLICY_PATH) 
    env = SevenWondersAECEnv(
        num_players=3,
        wonder_selection=None,
    )

    try:
        env.reset(seed=42) 

        for _ in range(3): 
            agent_name = env.agent_selection

            observation, _, terminated, truncated, _ = env.last() 

            assert not terminated 
            assert not truncated 

            action = policy.act(observation) 

            assert observation["action_mask"][action] == 1

            print(f"{agent_name} selected legal action {action}")

            env.step(action)

    finally:
        env.close() 

if __name__ == "__main__": 
    main() 