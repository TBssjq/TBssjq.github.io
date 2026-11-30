import unittest

import minigrid
import gymnasium as gym

from minigrid_lab.rewards import RewardShapingWrapper


class RewardWrapperTests(unittest.TestCase):
    def make_env(self, scheme):
        env = gym.make("MiniGrid-Empty-5x5-v0", max_steps=32)
        return RewardShapingWrapper(env, scheme=scheme, gamma=0.9, step_cost=0.02, potential_scale=0.5)

    def test_sparse_preserves_original_reward(self):
        env = self.make_env("sparse")
        try:
            env.reset(seed=7)
            _, reward, _, _, info = env.step(2)
            self.assertEqual(reward, info["base_reward"])
        finally:
            env.close()

    def test_step_penalty_formula(self):
        env = self.make_env("step_penalty")
        try:
            env.reset(seed=7)
            _, reward, _, _, info = env.step(2)
            self.assertAlmostEqual(reward, info["base_reward"] - 0.02)
        finally:
            env.close()

    def test_potential_formula(self):
        env = self.make_env("potential")
        try:
            env.reset(seed=7)
            _, reward, _, _, info = env.step(2)
            expected = info["base_reward"] + 0.5 * (
                0.9 * info["potential_after"] - info["potential_before"]
            )
            self.assertAlmostEqual(reward, expected)
        finally:
            env.close()

    def test_unknown_scheme_fails(self):
        with self.assertRaises(ValueError):
            self.make_env("unknown")

    def test_raw_return_resets(self):
        env = self.make_env("sparse")
        try:
            env.reset(seed=7)
            env.step(2)
            _, info = env.reset(seed=8)
            self.assertEqual(info["episode_raw_return"], 0.0)
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
