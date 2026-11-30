import tempfile
import unittest
from pathlib import Path

import torch
from torch import nn

from cnn_lab.config import PROJECT_ROOT
from cnn_lab.model import SmallCNN, load_checkpoint, save_checkpoint


class ModelTests(unittest.TestCase):
    def test_forward_and_backward_shapes(self):
        torch.manual_seed(7)
        model = SmallCNN(num_classes=10, dropout=0.3)
        for batch_size in (1, 4):
            inputs = torch.randn(batch_size, 3, 32, 32)
            outputs = model(inputs)
            self.assertEqual(outputs.shape, (batch_size, 10))
            self.assertTrue(torch.isfinite(outputs).all())

        inputs = torch.randn(4, 3, 32, 32)
        targets = torch.tensor([0, 1, 2, 3])
        loss = nn.CrossEntropyLoss()(model(inputs), targets)
        loss.backward()
        first_weight = model.features[0].layers[0].weight
        self.assertIsNotNone(first_weight.grad)
        self.assertTrue(torch.isfinite(first_weight.grad).all())
        self.assertLess(sum(parameter.numel() for parameter in model.parameters()), 1_000_000)

    def test_checkpoint_round_trip(self):
        torch.manual_seed(11)
        model = SmallCNN(num_classes=10, dropout=0.25).eval()
        inputs = torch.randn(2, 3, 32, 32)
        expected = model(inputs)
        artifact_root = PROJECT_ROOT / ".artifacts"
        artifact_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifact_root) as directory:
            checkpoint_path = Path(directory) / "model.pt"
            save_checkpoint(
                checkpoint_path,
                model,
                class_names=("airplane", "automobile", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"),
                mean=(0.4914, 0.4822, 0.4465),
                std=(0.2470, 0.2435, 0.2616),
                input_size=(3, 32, 32),
                training_config={"seed": 42},
                epoch=3,
                metrics={"validation_accuracy": 0.5},
            )
            loaded, metadata = load_checkpoint(checkpoint_path)
            self.assertFalse(loaded.training)
            self.assertEqual(metadata["epoch"], 3)
            self.assertEqual(metadata["model_config"]["dropout"], 0.25)
            torch.testing.assert_close(loaded(inputs), expected, rtol=0, atol=0)

    def test_invalid_dropout(self):
        with self.assertRaises(ValueError):
            SmallCNN(dropout=1.0)


if __name__ == "__main__":
    unittest.main()
