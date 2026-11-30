import unittest

import numpy as np
import torch
from PIL import Image
from torchvision.transforms import v2

from cnn_lab.data import make_transforms, stratified_validation_indices


class DataTests(unittest.TestCase):
    def test_augmentation_switch(self):
        plain = make_transforms(False, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
        augmented = make_transforms(True, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
        plain_types = [type(operation) for operation in plain.transforms]
        augmented_types = [type(operation) for operation in augmented.transforms]
        self.assertNotIn(v2.RandomCrop, plain_types)
        self.assertNotIn(v2.RandomHorizontalFlip, plain_types)
        self.assertIn(v2.RandomCrop, augmented_types)
        self.assertIn(v2.RandomHorizontalFlip, augmented_types)
        self.assertIn(v2.Normalize, plain_types)
        self.assertIn(v2.Normalize, augmented_types)

    def test_normalization_and_shape(self):
        pixels = np.arange(32 * 32 * 3, dtype=np.uint8).reshape(32, 32, 3)
        image = Image.fromarray(pixels, mode="RGB")
        mean = np.array([0.4914, 0.4822, 0.4465], dtype=np.float32)
        std = np.array([0.2470, 0.2435, 0.2616], dtype=np.float32)
        expected = (pixels.astype(np.float32) / 255.0 - mean) / std
        expected = torch.from_numpy(expected.transpose(2, 0, 1))
        transformed = make_transforms(False, mean, std)(image)
        self.assertEqual(transformed.shape, (3, 32, 32))
        self.assertEqual(transformed.dtype, torch.float32)
        torch.testing.assert_close(transformed, expected, rtol=1e-6, atol=1e-6)

        augmented = make_transforms(True, mean, std)(image)
        self.assertEqual(augmented.shape, (3, 32, 32))
        self.assertEqual(augmented.dtype, torch.float32)

    def test_stratified_split_is_repeatable(self):
        targets = list(range(10)) * 10
        first = stratified_validation_indices(targets, 0.2, 42)
        second = stratified_validation_indices(targets, 0.2, 42)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 20)
        selected_targets = [targets[index] for index in first]
        for class_index in range(10):
            self.assertEqual(selected_targets.count(class_index), 2)


if __name__ == "__main__":
    unittest.main()
