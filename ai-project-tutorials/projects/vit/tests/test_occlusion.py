import unittest

import torch

from vit_lab.occlusion import apply_occlusion, make_grid_images, occluded_patch_count, patch_mask


class OcclusionTests(unittest.TestCase):
    def test_ten_percent_uses_exact_patch_count(self):
        images = torch.ones(2, 3, 224, 224)
        output, mask = apply_occlusion(images, 16, 0.10, 3407)
        self.assertEqual(output.shape, images.shape)
        self.assertEqual(mask.shape, (2, 1, 224, 224))
        self.assertEqual(int(mask[0].sum()) // 256, 20)
        self.assertEqual(int(mask[1].sum()) // 256, 20)

    def test_thirty_percent_uses_exact_patch_count(self):
        images = torch.ones(1, 3, 64, 64)
        _, mask = apply_occlusion(images, 16, 0.30, 3407)
        self.assertEqual(int(mask.sum()) // 256, 5)
        self.assertEqual(occluded_patch_count(196, 0.30), 59)

    def test_same_seed_is_reproducible(self):
        generator = torch.Generator().manual_seed(7)
        images = torch.rand(3, 3, 64, 64, generator=generator)
        first, first_mask = apply_occlusion(images, 16, 0.30, 99)
        second, second_mask = apply_occlusion(images, 16, 0.30, 99)
        third, _ = apply_occlusion(images, 16, 0.30, 100)
        self.assertTrue(torch.equal(first, second))
        self.assertTrue(torch.equal(first_mask, second_mask))
        self.assertFalse(torch.equal(first_mask, third))

    def test_zero_ratio_keeps_image_unchanged(self):
        images = torch.rand(2, 3, 32, 32)
        output, mask = apply_occlusion(images, 16, 0.0, 1)
        self.assertTrue(torch.equal(images, output))
        self.assertFalse(mask.any())

    def test_patch_mask_counts(self):
        mask = patch_mask(2, 14, 0.10, 3407)
        self.assertEqual(mask.shape, (2, 1, 14, 14))
        self.assertEqual(int(mask[0].sum()), 20)
        self.assertEqual(int(mask[1].sum()), 20)

    def test_grid_images_use_patch_boundaries(self):
        images = torch.zeros(1, 3, 32, 32)
        display = make_grid_images(images, 16)
        self.assertEqual(display.shape, images.shape)
        self.assertTrue(torch.all(display[:, :, 0, :] == 0.85))
        self.assertTrue(torch.all(display[:, :, :, 0] == 0.85))

    def test_invalid_ratio_fails_immediately(self):
        with self.assertRaises(ValueError):
            apply_occlusion(torch.ones(1, 3, 32, 32), 16, 1.1, 1)


if __name__ == "__main__":
    unittest.main()
