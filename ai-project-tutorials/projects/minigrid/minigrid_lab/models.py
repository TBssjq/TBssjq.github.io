from stable_baselines3 import DQN, PPO

from .networks import MiniGridFeaturesExtractor


def policy_kwargs(features_dim):
    return {
        "features_extractor_class": MiniGridFeaturesExtractor,
        "features_extractor_kwargs": {"features_dim": features_dim},
        "normalize_images": False,
    }


def create_model(algorithm, env, parameters, features_dim, seed):
    common = {
        "policy": "MultiInputPolicy",
        "env": env,
        "policy_kwargs": policy_kwargs(features_dim),
        "seed": seed,
        "device": "cpu",
        "verbose": 1,
    }
    if algorithm == "PPO":
        return PPO(**common, **parameters)
    if algorithm == "DQN":
        return DQN(**common, **parameters)
    raise ValueError(f"不支持的算法: {algorithm}")


def load_model(algorithm, path, env=None):
    custom_objects = {"features_extractor_class": MiniGridFeaturesExtractor}
    if algorithm == "PPO":
        return PPO.load(path, env=env, custom_objects=custom_objects)
    if algorithm == "DQN":
        return DQN.load(path, env=env, custom_objects=custom_objects)
    raise ValueError(f"不支持的算法: {algorithm}")
