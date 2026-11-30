from pathlib import Path

from PIL import Image
import torch
from torch.utils.data import DataLoader, Dataset
from torchvision import datasets, transforms
from torchvision.transforms import InterpolationMode

from .config import LabConfig
from .occlusion import apply_occlusion


CIFAR10_INDEX = {
    "airplane": 0,
    "automobile": 1,
    "bird": 2,
    "cat": 3,
    "deer": 4,
    "dog": 5,
    "frog": 6,
    "horse": 7,
    "ship": 8,
    "truck": 9,
}


class FixedCifarSubset(Dataset):
    """保留 CIFAR-10 原始索引的固定类别子集。"""

    def __init__(self, base: datasets.CIFAR10, indices: list[int], transform=None):
        self.base = base
        self.indices = indices
        self.transform = transform

    def __len__(self) -> int:
        return len(self.indices)

    def __getitem__(self, index: int):
        original_index = self.indices[index]
        image, original_label = self.base[original_index]
        if self.transform is not None:
            image = self.transform(image)
        return image, original_label, original_index

    def raw_image(self, original_index: int) -> Image.Image:
        """读取未经标准化与增强的 CIFAR-10 图片。"""
        array = self.base.data[original_index]
        return Image.fromarray(array).convert("RGB")


def fixed_indices(
    base: datasets.CIFAR10,
    classes: tuple[str, ...],
    per_class: int,
    seed: int,
    excluded_indices: set[int] | None = None,
) -> tuple[list[int], dict[int, int]]:
    """按类别独立抽样，保证每个类别的样本数量一致。"""
    original_labels = torch.tensor(base.targets)
    selected: list[int] = []
    label_map: dict[int, int] = {}
    for new_label, class_name in enumerate(classes):
        candidates = torch.where(original_labels == CIFAR10_INDEX[class_name])[0]
        if excluded_indices:
            excluded = torch.tensor(sorted(excluded_indices), dtype=torch.long)
            candidates = candidates[~torch.isin(candidates, excluded)]
        generator = torch.Generator(device="cpu")
        generator.manual_seed(seed + new_label)
        permutation = torch.randperm(len(candidates), generator=generator)
        if len(permutation) < per_class:
            raise ValueError(f"{class_name} 只有 {len(permutation)} 张图片，无法抽取 {per_class} 张")
        chosen = candidates[permutation[:per_class]].tolist()
        selected.extend(chosen)
        label_map[CIFAR10_INDEX[class_name]] = new_label
    return selected, label_map


def _relabel_collate(batch, label_map: dict[int, int]):
    images = torch.stack([item[0] for item in batch])
    labels = torch.tensor([label_map[item[1]] for item in batch], dtype=torch.long)
    original_indices = torch.tensor([item[2] for item in batch], dtype=torch.long)
    return images, labels, original_indices


def build_transforms(config: LabConfig, train: bool = False):
    """使用 ViT ImageNet-1K 权重的标准化参数。"""
    operations = []
    if train:
        operations.append(transforms.RandomHorizontalFlip(p=0.5))
    operations.extend([
        transforms.Resize(config.resize_size, interpolation=InterpolationMode.BILINEAR, antialias=True),
        transforms.CenterCrop(config.image_size),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    return transforms.Compose(operations)


def build_datasets(config: LabConfig, data_dir: str | Path | None = None):
    """读取真实 CIFAR-10，并构造训练、验证、测试固定子集。"""
    root = Path(data_dir) if data_dir else Path(config.data_dir) if config.data_dir else Path(__file__).resolve().parents[1] / "data"
    train_base = datasets.CIFAR10(root=str(root), train=True, download=True)
    test_base = datasets.CIFAR10(root=str(root), train=False, download=True)
    train_indices, label_map = fixed_indices(
        train_base, config.classes, config.train_per_class, config.split_seed,
    )
    val_indices, _ = fixed_indices(
        train_base, config.classes, config.val_per_class, config.split_seed + 10000,
        excluded_indices=set(train_indices),
    )
    test_indices, _ = fixed_indices(
        test_base, config.classes, config.test_per_class, config.split_seed + 20000,
    )
    overlap = set(train_indices).intersection(val_indices)
    if overlap:
        raise RuntimeError("训练集与验证集出现重复样本")
    train_set = FixedCifarSubset(train_base, train_indices, build_transforms(config, train=True))
    val_set = FixedCifarSubset(train_base, val_indices, build_transforms(config, train=False))
    test_set = FixedCifarSubset(test_base, test_indices, build_transforms(config, train=False))
    return train_set, val_set, test_set, label_map


def build_loader(
    dataset: FixedCifarSubset,
    label_map: dict[int, int],
    config: LabConfig,
    shuffle: bool = False,
) -> DataLoader:
    """构造保留原始索引的 DataLoader。"""
    generator = torch.Generator(device="cpu")
    generator.manual_seed(config.seed + 1)
    return DataLoader(
        dataset,
        batch_size=config.batch_size,
        shuffle=shuffle,
        num_workers=config.num_workers,
        generator=generator,
        collate_fn=lambda batch: _relabel_collate(batch, label_map),
    )


def apply_training_occlusion(
    images: torch.Tensor,
    epoch: int,
    batch_index: int,
    config: LabConfig,
) -> torch.Tensor:
    """按固定概率为训练批次加入约 10% 或约 30% Patch 遮挡。"""
    seed = config.augmentation_seed + epoch * 100000 + batch_index
    generator = torch.Generator(device="cpu")
    generator.manual_seed(seed)
    if torch.rand((), generator=generator).item() >= config.occlusion_probability:
        return images
    ratio = (0.10, 0.30)[torch.randint(0, 2, (), generator=generator).item()]
    occluded, _ = apply_occlusion(images, config.patch_size, ratio, seed + 1)
    return occluded
