import unittest

from cnn_lab.config import DEFAULT_CONFIG_PATH, load_experiment_config


class ConfigTests(unittest.TestCase):
    def test_profiles(self):
        smoke = load_experiment_config(DEFAULT_CONFIG_PATH, "smoke")
        full = load_experiment_config(DEFAULT_CONFIG_PATH, "full")
        self.assertEqual(smoke.epochs, 1)
        self.assertEqual(smoke.train_limit, 1024)
        self.assertFalse(smoke.augment)
        self.assertEqual(smoke.dropout, 0.0)
        self.assertEqual(full.epochs, 20)
        self.assertIsNone(full.train_limit)
        self.assertIsNone(full.test_limit)

    def test_explicit_overrides(self):
        config = load_experiment_config(
            DEFAULT_CONFIG_PATH,
            "smoke",
            augment=True,
            dropout=0.4,
            epochs=2,
            seed=7,
        )
        self.assertTrue(config.augment)
        self.assertEqual(config.dropout, 0.4)
        self.assertEqual(config.epochs, 2)
        self.assertEqual(config.seed, 7)

    def test_invalid_dropout(self):
        with self.assertRaises(ValueError):
            load_experiment_config(DEFAULT_CONFIG_PATH, "smoke", dropout=1.0)


if __name__ == "__main__":
    unittest.main()
