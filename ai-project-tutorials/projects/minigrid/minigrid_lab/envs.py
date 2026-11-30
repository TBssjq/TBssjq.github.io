import gymnasium as gym
import numpy as np
import minigrid
from gymnasium import spaces
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

from .rewards import RewardShapingWrapper


class MiniGridObservationWrapper(gym.ObservationWrapper):
    def __init__(self, env):
        super().__init__(env)
        image_space = env.observation_space.spaces["image"]
        direction_space = env.observation_space.spaces["direction"]
        self.observation_space = spaces.Dict({
            "image": spaces.Box(
                low=0,
                high=255,
                shape=(image_space.shape[2], image_space.shape[0], image_space.shape[1]),
                dtype=np.uint8,
            ),
            "direction": direction_space,
        })

    def observation(self, observation):
        return {
            "image": np.ascontiguousarray(observation["image"].transpose(2, 0, 1)),
            "direction": observation["direction"],
        }


def make_env(env_id, reward_scheme="sparse", max_steps=None, render_mode=None, gamma=0.99,
             step_cost=0.01, potential_scale=0.2):
    kwargs = {"render_mode": render_mode}
    if max_steps is not None:
        kwargs["max_steps"] = max_steps
    env = gym.make(env_id, **kwargs)
    rewarded_env = RewardShapingWrapper(
        env,
        scheme=reward_scheme,
        gamma=gamma,
        step_cost=step_cost,
        potential_scale=potential_scale,
    )
    return MiniGridObservationWrapper(rewarded_env)


def make_train_env(env_id, reward_scheme, max_steps, n_envs, gamma, step_cost, potential_scale):
    def factory():
        env = make_env(
            env_id,
            reward_scheme=reward_scheme,
            max_steps=max_steps,
            gamma=gamma,
            step_cost=step_cost,
            potential_scale=potential_scale,
        )
        return Monitor(env)

    return DummyVecEnv([factory for _ in range(n_envs)])
