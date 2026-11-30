from pathlib import Path
import tempfile
import unittest

import torch
from PIL import Image
from torchvision.models import ViT_B_16_Weights

from vit_lab.config import load_config
from vit_lab.data import build_transforms
from vit_lab.model import create_model, load_checkpoint, save_checkpoint


class ModelTests(unittest.TestCase):
    def test_config_shapes(self):
        config = load_config("smoke")
        self.assertEqual(config.image_size, 224)
        self.assertEqual(config.patch_size, 16)
        self.assertEqual(config.grid_size, 14)
        self.assertEqual(config.num_patches, 196)
        self.assertEqual(len(config.classes), 5)

    def test_real_architecture_tensor_shapes_without_weight_download(self):
        model, weights = create_model(5, pretrained=False)
        self.assertIsNone(weights)
        images = torch.randn(2, 3, 224, 224)
        with torch.inference_mode():
            patches = model.conv_proj(images)
            tokens = patches.flatten(2).transpose(1, 2)
            logits = model(images)
        self.assertEqual(patches.shape, (2, 768, 14, 14))
        self.assertEqual(tokens.shape, (2, 196, 768))
        self.assertEqual(model.class_token.shape, (1, 1, 768))
        self.assertEqual(model.encoder.pos_embedding.shape, (1, 197, 768))
        self.assertEqual(logits.shape, (2, 5))

    def test_preprocessing_matches_official_weights(self):
        config = load_config("smoke")
        pixels = torch.randint(0, 256, (32, 32, 3), dtype=torch.uint8)
        image = Image.fromarray(pixels.numpy())
        expected = ViT_B_16_Weights.IMAGENET1K_V1.transforms()(image)
        actual = build_transforms(config, train=False)(image)
        self.assertTrue(torch.equal(expected, actual))

    def test_only_classification_head_is_trainable(self):
        model, _ = create_model(5, pretrained=False)
        self.assertFalse(any(parameter.requires_grad for parameter in model.conv_proj.parameters()))
        self.assertFalse(any(parameter.requires_grad for parameter in model.encoder.parameters()))
        self.assertFalse(model.class_token.requires_grad)
        self.assertTrue(all(parameter.requires_grad for parameter in model.heads.parameters()))
        self.assertEqual(sum(parameter.numel() for parameter in model.heads.parameters()), 768 * 5 + 5)

    def test_checkpoint_round_trip_without_download(self):
        config = load_config("smoke").to_dict()
        model, _ = create_model(5, pretrained=False)
        model.eval()
        images = torch.randn(1, 3, 224, 224)
        with torch.inference_mode():
            expected = model(images)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            path = Path(directory) / "best_model.pt"
            save_checkpoint(path, model, config, 1, 0.5)
            loaded, checkpoint = load_checkpoint(path)
            with torch.inference_mode():
                actual = loaded(images)
        self.assertTrue(torch.equal(expected, actual))
        self.assertEqual(checkpoint["epoch"], 1)
        self.assertTrue(torch.allclose(expected, actual))


if __name__ == "__main__":
    unittest.main()
