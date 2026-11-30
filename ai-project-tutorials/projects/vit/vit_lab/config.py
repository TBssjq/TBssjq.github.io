from dataclasses import dataclass, field
import json
from pathlib import Path
import random
from typing import Any

import torch


DEFAULT_CLASSES = ("airplane", "automobile", "bird", "cat", "deer")
CONDITIONS = (("clear", 0.0), ("occlusion_10", 0.10), ("occlusion_30", 0.30))


@dataclass
class LabConfig:
    profile: str
    data_dir: str | None = None
    classes: tuple[str, ...] = DEFAULT_CLASSES
    train_per_class: int = 400
    val_per_class: int = 100
    test_per_class: int = 200
    epochs: int = 8
    batch_size: int = 32
    learning_rate: float = 1e-3
    weight_decay: float = 0.0
    num_workers: int = 0
    image_size: int = 224
    resize_size: int = 256
    patch_size: int = 16
    seed: int = 2025
    split_seed: int = 1107
    occlusion_seed: int = 3407
    augmentation_seed: int = 2718
    occlusion_probability: float = 0.5
    class_names: dict[int, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 3 <= len(self.classes) <= 5:
            raise ValueError("classes 必须包含 3 到 5 个 CIFAR-10 类别")
        if self.image_size % self.patch_size != 0:
            raise ValueError("image_size 必须能够被 patch_size 整除")
        if self.epochs < 1 or self.batch_size < 1:
            raise ValueError("epochs 和 batch_size 必须为正整数")
        if not 0.0 <= self.occlusion_probability <= 1.0:
            raise ValueError("occlusion_probability 必须位于 [0, 1]")

    @property
    def num_patches(self) -> int:
        return (self.image_size // self.patch_size) ** 2

    @property
    def grid_size(self) -> int:
        return self.image_size // self.patch_size

    def to_dict(self) -> dict[str, Any]:
        data = self.__dict__.copy()
        data["classes"] = list(self.classes)
        data["num_patches"] = self.num_patches
        data["grid_size"] = self.grid_size
        return data


def load_config(
    profile: str = "smoke",
    config_path: str | Path | None = None,
    data_dir: str | Path | None = None,
) -> LabConfig:
    """读取 JSON 配置，并允许调用方覆盖本地数据目录。"""
    if profile not in {"smoke", "full"}:
        raise ValueError("profile 必须为 smoke 或 full")
    path = Path(config_path) if config_path else Path(__file__).resolve().parents[1] / "configs" / "default.json"
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    profile_data = document["profiles"][profile]
    defaults = document.get("defaults", {})
    values = {**defaults, **profile_data}
    if data_dir is not None:
        values["data_dir"] = str(data_dir)
    classes = tuple(values.get("classes", DEFAULT_CLASSES))
    known_fields = LabConfig.__dataclass_fields__
    config = LabConfig(
        profile=profile,
        classes=classes,
        **{key: value for key, value in values.items() if key in known_fields and key != "classes"},
    )
    config.class_names = {index: name for index, name in enumerate(config.classes)}
    return config


def config_from_saved(saved: dict[str, Any], profile: str) -> LabConfig:
    """用检查点中的实验参数覆盖当前 profile 默认值。"""
    config = load_config(profile)
    known_fields = LabConfig.__dataclass_fields__
    for key, value in saved.items():
        if key in known_fields and key != "profile":
            setattr(config, key, tuple(value) if key == "classes" else value)
    config.profile = profile
    config.class_names = {index: name for index, name in enumerate(config.classes)}
    config.__post_init__()
    return config


def set_seed(seed: int) -> None:
    """固定 Python、PyTorch CPU 与 CUDA 的随机种子。"""
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
