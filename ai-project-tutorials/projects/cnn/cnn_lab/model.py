from pathlib import Path
from typing import Any

import torch
from torch import nn


CHECKPOINT_FORMAT_VERSION = 1


class ConvBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),
        )

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        return self.layers(inputs)


class SmallCNN(nn.Module):
    def __init__(self, num_classes: int = 10, dropout: float = 0.0):
        super().__init__()
        if not 0 <= dropout < 1:
            raise ValueError("dropout 必须位于 [0, 1)")
        self.dropout_probability = float(dropout)
        self.features = nn.Sequential(
            ConvBlock(3, 32),
            ConvBlock(32, 64),
            ConvBlock(64, 128),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128 * 4 * 4, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout),
            nn.Linear(128, num_classes),
        )

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        features = self.features(inputs)
        return self.classifier(features)


def save_checkpoint(
    path: str | Path,
    model: SmallCNN,
    *,
    class_names: list[str] | tuple[str, ...],
    mean: list[float] | tuple[float, ...],
    std: list[float] | tuple[float, ...],
    input_size: tuple[int, int, int],
    training_config: dict[str, Any],
    epoch: int,
    metrics: dict[str, float],
) -> None:
    checkpoint_path = Path(path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "format_version": CHECKPOINT_FORMAT_VERSION,
        "model_state": model.state_dict(),
        "model_config": {
            "num_classes": len(class_names),
            "dropout": model.dropout_probability,
        },
        "class_names": list(class_names),
        "normalization": {"mean": list(mean), "std": list(std)},
        "input_size": list(input_size),
        "training_config": training_config,
        "epoch": int(epoch),
        "metrics": metrics,
        "torch_version": str(torch.__version__),
    }
    temporary_path = checkpoint_path.with_name(checkpoint_path.name + ".tmp")
    torch.save(checkpoint, temporary_path)
    temporary_path.replace(checkpoint_path)


def load_checkpoint(path: str | Path, device: str | torch.device = "cpu") -> tuple[SmallCNN, dict]:
    checkpoint_path = Path(path)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if checkpoint.get("format_version") != CHECKPOINT_FORMAT_VERSION:
        raise ValueError("模型文件版本不受支持")
    model_config = checkpoint["model_config"]
    model = SmallCNN(
        num_classes=model_config["num_classes"],
        dropout=model_config["dropout"],
    ).to(device)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()
    metadata = {key: value for key, value in checkpoint.items() if key not in {"model_state", "format_version"}}
    return model, metadata
