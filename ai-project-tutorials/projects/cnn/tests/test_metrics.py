import tempfile
import unittest
from pathlib import Path

import numpy as np

from cnn_lab.config import PROJECT_ROOT
from cnn_lab.metrics import (
    compute_classification_metrics,
    plot_confusion_matrix,
    plot_training_curves,
    write_history_csv,
    write_json,
    write_per_class_csv,
)


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.class_names = ["airplane", "automobile", "bird"]
        self.targets = [0, 0, 1, 1, 2]
        self.predictions = [0, 1, 1, 2, 2]

    def test_metrics_and_confusion_matrix(self):
        metrics, matrix = compute_classification_metrics(
            self.targets,
            self.predictions,
            self.class_names,
        )
        self.assertAlmostEqual(metrics["accuracy"], 0.6)
        self.assertAlmostEqual(metrics["macro_precision"], 2 / 3)
        self.assertAlmostEqual(metrics["macro_recall"], 2 / 3)
        self.assertAlmostEqual(metrics["macro_f1"], 11 / 18)
        np.testing.assert_array_equal(
            matrix,
            np.array([[1, 1, 0], [0, 1, 1], [0, 0, 1]], dtype=np.int64),
        )
        self.assertEqual(metrics["per_class"][0]["accuracy"], 0.5)
        self.assertEqual(metrics["per_class"][1]["accuracy"], 0.5)
        self.assertEqual(metrics["per_class"][2]["accuracy"], 1.0)

    def test_missing_class_has_finite_zero_metrics(self):
        metrics, _ = compute_classification_metrics(
            [0, 0],
            [0, 0],
            ["present", "missing"],
        )
        self.assertEqual(metrics["per_class"][1]["support"], 0)
        self.assertEqual(metrics["per_class"][1]["precision"], 0.0)
        self.assertEqual(metrics["per_class"][1]["recall"], 0.0)
        self.assertEqual(metrics["per_class"][1]["f1"], 0.0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            compute_classification_metrics([0], [0, 1], self.class_names)
        with self.assertRaises(ValueError):
            compute_classification_metrics([], [], self.class_names)
        with self.assertRaises(ValueError):
            compute_classification_metrics([3], [0], self.class_names)

    def test_csv_json_and_plot_outputs(self):
        metrics, matrix = compute_classification_metrics(
            self.targets,
            self.predictions,
            self.class_names,
        )
        artifact_root = PROJECT_ROOT / ".artifacts"
        artifact_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifact_root) as directory:
            output = Path(directory)
            write_json(output / "metrics.json", metrics)
            write_per_class_csv(output / "per_class.csv", metrics["per_class"])
            write_history_csv(
                output / "history.csv",
                [
                    {
                        "epoch": 1,
                        "train_loss": 1.0,
                        "train_accuracy": 0.4,
                        "validation_loss": 1.1,
                        "validation_accuracy": 0.35,
                        "learning_rate": 0.001,
                        "epoch_seconds": 0.1,
                    }
                ],
            )
            plot_confusion_matrix(output / "confusion_matrix.png", matrix, self.class_names)
            plot_training_curves(output / "training_curves.png", [
                {
                    "epoch": 1,
                    "train_loss": 1.0,
                    "train_accuracy": 0.4,
                    "validation_loss": 1.1,
                    "validation_accuracy": 0.35,
                }
            ])
            for filename in (
                "metrics.json",
                "per_class.csv",
                "history.csv",
                "confusion_matrix.png",
                "training_curves.png",
            ):
                self.assertGreater((output / filename).stat().st_size, 0)
            self.assertEqual((output / "confusion_matrix.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
