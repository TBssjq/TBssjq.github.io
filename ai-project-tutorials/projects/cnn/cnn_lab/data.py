from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import torch
from torch.utils.data import DataLoader, Subset
from torchvision.datasets import CIFAR10
from torchvision.transforms import v2

from .config import ExperimentConfig


@dataclass(frozen=True)
class DataBundle:
    train_loader: DataLoader
    validation_loader: DataLoader
    test_loader: DataLoader
    split_info: dict


def make_transforms(
    augment: bool,
    mean: Sequence[float],
    std: Sequence[float],
    image_size: tuple[int, int, int] = (3, 32, 32),
) -> v2.Compose:
    operations = []
    if augment:
        operations.extend(
            [
                v2.RandomCrop(image_size[1:], padding=4, padding_mode="reflect"),
                v2.RandomHorizontalFlip(p=0.5),
            ]
        )
    operations.extend(
        [
            v2.ToImage(),
            v2.ToDtype(torch.float32, scale=True),
            v2.Normalize(mean=tuple(mean), std=tuple(std)),
        ]
    )
    return v2.Compose(operations)


def stratified_validation_indices(
    targets: Sequence[int],
    validation_fraction: float,
    seed: int,
) -> list[int]:
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction 必须位于 (0, 1)")
    if not targets:
        raise ValueError("targets 不能为空")

    generator = torch.Generator().manual_seed(seed)
    label_tensor = torch.as_tensor(targets, dtype=torch.long)
    validation_indices = []
    for class_index in range(10):
        class_indices = torch.nonzero(label_tensor == class_index, as_tuple=False).flatten()
        if class_indices.numel() < 2:
            raise ValueError("每个类别至少需要两个训练样本")
        permutation = torch.randperm(class_indices.numel(), generator=generator)
        class_indices = class_indices[permutation]
        count = max(1, int(round(class_indices.numel() * validation_fraction)))
        if count >= class_indices.numel():
            raise ValueError("验证集划分不能占满任何一个类别")
        validation_indices.extend(class_indices[:count].tolist())
    return sorted(validation_indices)


def _take_prefix(dataset, limit: int | None, field_name: str):
    if limit is None:
        return dataset
    if limit <= 0 or limit > len(dataset):
        raise ValueError(f"{field_name} 必须位于 [1, {len(dataset)}]")
    return Subset(dataset, range(limit))


def create_data_loaders(
    config: ExperimentConfig,
    data_root: str | Path,
    download: bool = True,
) -> DataBundle:
    root = Path(data_root)
    train_transform = make_transforms(config.augment, config.mean, config.std, config.input_size)
    validation_transform = make_transforms(False, config.mean, config.std, config.input_size)
    test_transform = make_transforms(False, config.mean, config.std, config.input_size)

    train_source = CIFAR10(root=root, train=True, download=download, transform=train_transform)
    validation_source = CIFAR10(root=root, train=True, download=False, transform=validation_transform)
    test_source = CIFAR10(root=root, train=False, download=download, transform=test_transform)

    validation_indices = stratified_validation_indices(
        train_source.targets,
        config.validation_fraction,
        config.seed,
    )
    validation_set = set(validation_indices)
    training_indices = [index for index in range(len(train_source)) if index not in validation_set]

    training_subset = Subset(train_source, training_indices)
    validation_subset = Subset(validation_source, validation_indices)
    training_subset = _take_prefix(training_subset, config.train_limit, "train_limit")
    validation_subset = _take_prefix(validation_subset, config.validation_limit, "validation_limit")
    test_subset = _take_prefix(test_source, config.test_limit, "test_limit")

    generator = torch.Generator().manual_seed(config.seed)
    train_loader = DataLoader(
        training_subset,
        batch_size=config.batch_size,
        shuffle=True,
        num_workers=config.num_workers,
        generator=generator,
    )
    validation_loader = DataLoader(
        validation_subset,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
    )
    test_loader = DataLoader(
        test_subset,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
    )
    split_info = {
        "training_source": "CIFAR-10 official training split",
        "validation_source": "stratified subset of CIFAR-10 official training split",
        "test_source": "CIFAR-10 official test split",
        "validation_fraction": config.validation_fraction,
        "split_seed": config.seed,
        "training_size": len(training_subset),
        "validation_size": len(validation_subset),
        "test_size": len(test_subset),
        "training_and_validation_overlap": 0,
    }
    return DataBundle(train_loader, validation_loader, test_loader, split_info)


def create_test_loader(
    config: ExperimentConfig,
    data_root: str | Path,
    download: bool,
    mean: Sequence[float],
    std: Sequence[float],
    input_size: tuple[int, int, int],
    test_limit: int | None,
) -> tuple[DataLoader, int]:
    transform = make_transforms(False, mean, std, input_size)
    dataset = CIFAR10(root=Path(data_root), train=False, download=download, transform=transform)
    dataset = _take_prefix(dataset, test_limit, "test_limit")
    loader = DataLoader(
        dataset,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
    )
    return loader, len(dataset)
