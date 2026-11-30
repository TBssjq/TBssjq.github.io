import tempfile
import unittest
from pathlib import Path

from stable_baselines3 import PPO

from minigrid_lab.envs import make_env, make_train_env
from minigrid_lab.evaluate import evaluate_model
from minigrid_lab.models import policy_kwargs


class EvaluationTests(unittest.TestCase):
    def test_fixed_seeds_are_reproducible(self):
        env = make_train_env("MiniGrid-Empty-5x5-v0", "sparse", 32, 1, 0.99, 0.01, 0.2)
        try:
            model = PPO(
                "MultiInputPolicy",
                env,
                policy_kwargs=policy_kwargs(16),
                n_steps=16,
                batch_size=16,
                n_epochs=1,
                seed=11,
                device="cpu",
            )
            first = evaluate_model(model, "MiniGrid-Empty-5x5-v0", 32, 2, 500)
            second = evaluate_model(model, "MiniGrid-Empty-5x5-v0", 32, 2, 500)
            self.assertEqual(first, second)
        finally:
            env.close()

    def test_csv_contains_twenty_episodes(self):
        env = make_train_env("MiniGrid-Empty-5x5-v0", "sparse", 32, 1, 0.99, 0.01, 0.2)
        output_root = Path(__file__).resolve().parents[2] / ".test-output"
        output_root.mkdir(exist_ok=True)
        try:
            model = PPO(
                "MultiInputPolicy",
                env,
                policy_kwargs=policy_kwargs(16),
                n_steps=16,
                batch_size=16,
                n_epochs=1,
                seed=12,
                device="cpu",
            )
            csv_path = output_root / "evaluation_test.csv"
            summary = evaluate_model(
                model,
                "MiniGrid-Empty-5x5-v0",
                32,
                20,
                600,
                output_csv=csv_path,
            )
            self.assertEqual(summary["episodes"], 20)
            self.assertEqual(len(csv_path.read_text(encoding="utf-8").splitlines()), 21)
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
