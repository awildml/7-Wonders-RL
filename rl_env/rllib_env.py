from ray.rllib.env.wrappers.pettingzoo_env import PettingZooEnv

from .seven_wonders_env import SevenWondersAECEnv


def make_rllib_env(configuration):
    num_players = configuration.get("num_players", 3)
    wonder_selection = configuration.get("wonder_selection")
    reward = configuration.get("reward") 
    env = SevenWondersAECEnv(
        num_players=num_players,
        wonder_selection=wonder_selection,
        reward=reward,
    )

    # Recording is opt-in. Existing tests and baseline runners keep their usual
    # behavior when no recording settings are supplied.
    recording = configuration.get("recording")
    if recording:
        from .replay_recorder import TrainingReplayWrapper

        env = TrainingReplayWrapper(env, **recording)

    return PettingZooEnv(env)
