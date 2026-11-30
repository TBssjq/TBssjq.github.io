import unittest

import torch

from vit_lab.metrics import compute_metrics, metrics_to_dict


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.classes = ("airplane", "automobile", "bird")
        self.targets = [0, 0, 1, 1, 2, 2]
        self.predictions = [0, 1, 1, 1, 2, 0]

    def test_confusion_matrix_and_accuracy(self):
        result = compute_metrics(self.targets, self.predictions, self.classes)
        self.assertEqual(result.confusion_matrix, [[1, 1, 0], [0, 2, 0], [1, 0, 1]])
        self.assertAlmostEqual(result.accuracy, 4 / 6)
        self.assertEqual(result.support, 6)

    def test_per_class_and_macro_metrics(self):
        result = compute_metrics(torch.tensor(self.targets), torch.tensor(self.predictions), self.classes)
        self.assertAlmostEqual(result.per_class[0]["precision"], 0.5)
        self.assertAlmostEqual(result.per_class[0]["recall"], 0.5)
        self.assertAlmostEqual(result.per_class[1]["precision"], 2 / 3)
        self.assertAlmostEqual(result.per_class[1]["recall"], 1.0)
        self.assertAlmostEqual(result.per_class[2]["f1"], 2 / 3)
        self.assertAlmostEqual(result.macro_precision, (0.5 + 2 / 3 + 1.0) / 3)
        self.assertAlmostEqual(result.macro_recall, (0.5 + 1.0 + 0.5) / 3)
        self.assertAlmostEqual(result.macro_f1, (0.5 + 0.8 + 2 / 3) / 3)

    def test_json_conversion_contains_required_fields(self):
        result = compute_metrics(self.targets, self.predictions, self.classes)
        document = metrics_to_dict(result)
        self.assertEqual(set(document), {
            "accuracy", "macro_precision", "macro_recall", "macro_f1",
            "support", "confusion_matrix", "per_class",
        })

    def test_empty_input_fails_immediately(self):
        with self.assertRaises(ValueError):
            compute_metrics([], [], self.classes)

    def test_length_mismatch_fails_immediately(self):
        with self.assertRaises(ValueError):
            compute_metrics([0], [0, 1], self.classes)


if __name__ == "__main__":
    unittest.main()
