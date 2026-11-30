import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "default.json"
DEFAULT_DATA_ROOT = PROJECT_ROOT / ".data"


@dataclass(frozen=True)
class ExperimentConfig:
    profile: str
    epochs: int
    batch_size: int
    learning_rate: float
    weight_decay: float
    seed: int
    num_workers: int
    augment: bool
    dropout: float
    validation_fraction: float
    train_limit: int | None
    validation_limit: int | None
    test_limit: int | None
    class_names: tuple[str, ...]
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    input_size: tuple[int, int, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _optional_positive_int(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} 必须为正整数或 null")
    return value


def _validate(config: ExperimentConfig) -> ExperimentConfig:
    if config.epochs <= 0:
        raise ValueError("epochs 必须为正整数")
    if config.batch_size <= 0:
        raise ValueError("batch_size 必须为正整数")
    if config.learning_rate <= 0:
        raise ValueError("learning_rate 必须为正数")
    if config.weight_decay < 0:
        raise ValueError("weight_decay 不能为负数")
    if config.num_workers < 0:
        raise ValueError("num_workers 不能为负数")
    if not 0 <= config.dropout < 1:
        raise ValueError("dropout 必须位于 [0, 1)")
    if not 0 < config.validation_fraction < 1:
        raise ValueError("validation_fraction 必须位于 (0, 1)")
    if len(config.class_names) != 10:
        raise ValueError("CIFAR-10 必须包含十个类别")
    if len(config.mean) != 3 or len(config.std) != 3:
        raise ValueError("mean 与 std 必须各包含三个数值")
    if any(value <= 0 for value in config.std):
        raise ValueError("std 中的每个数值必须为正数")
    if len(config.input_size) != 3 or config.input_size[0] != 3:
        raise ValueError("input_size 必须为三通道图像的形状")
    for name in ("train_limit", "validation_limit", "test_limit"):
        _optional_positive_int(getattr(config, name), name)
    return config


def load_experiment_config(
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    profile: str = "smoke",
    *,
    augment: bool | None = None,
    dropout: float | None = None,
    epochs: int | None = None,
    batch_size: int | None = None,
    learning_rate: float | None = None,
    seed: int | None = None,
    num_workers: int | None = None,
) -> ExperimentConfig:
    with Path(config_path).open(encoding="utf-8") as handle:
        document = json.load(handle)
    if profile not in document["profiles"]:
        raise ValueError(f"未知 profile: {profile}")

    profile_values = document["profiles"][profile]
    dataset = document["dataset"]
    values = {
        "profile": profile,
        "epochs": epochs if epochs is not None else profile_values["epochs"],
        "batch_size": batch_size if batch_size is not None else profile_values["batch_size"],
        "learning_rate": learning_rate if learning_rate is not None else profile_values["learning_rate"],
        "weight_decay": profile_values["weight_decay"],
        "seed": seed if seed is not None else profile_values["seed"],
        "num_workers": num_workers if num_workers is not None else profile_values["num_workers"],
        "augment": augment if augment is not None else profile_values["augment"],
        "dropout": dropout if dropout is not None else profile_values["dropout"],
        "validation_fraction": dataset["validation_fraction"],
        "train_limit": profile_values.get("train_limit"),
        "validation_limit": profile_values.get("validation_limit"),
        "test_limit": profile_values.get("test_limit"),
        "class_names": tuple(dataset["class_names"]),
        "mean": tuple(dataset["mean"]),
        "std": tuple(dataset["std"]),
        "input_size": tuple(dataset["input_size"]),
    }
    return _validate(ExperimentConfig(**values))
