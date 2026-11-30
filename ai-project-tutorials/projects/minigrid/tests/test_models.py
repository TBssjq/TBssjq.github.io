import unittest

import gymnasium as gym
import minigrid
import torch

from minigrid_lab.envs import make_env
from minigrid_lab.networks import MiniGridFeaturesExtractor


class FeatureExtractorTests(unittest.TestCase):
    def test_output_shape_and_gradient(self):
        env = make_env("MiniGrid-Empty-5x5-v0")
        try:
            extractor = MiniGridFeaturesExtractor(env.observation_space, features_dim=32)
            observation, _ = env.reset(seed=3)
            batch = {
                "image": torch.as_tensor(observation["image"]).unsqueeze(0),
                "direction": torch.as_tensor(observation["direction"]).unsqueeze(0),
            }
            output = extractor(batch)
            self.assertEqual(tuple(output.shape), (1, 32))
            output.sum().backward()
            self.assertIsNotNone(extractor.cnn[0].weight.grad)
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
