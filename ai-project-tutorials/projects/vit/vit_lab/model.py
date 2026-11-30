from pathlib import Path
from typing import Any

import torch
from torch import nn
from torchvision.models import ViT_B_16_Weights, vit_b_16


def create_model(
    num_classes: int,
    image_size: int = 224,
    patch_size: int = 16,
    pretrained: bool = True,
) -> tuple[nn.Module, ViT_B_16_Weights]:
    """加载 ImageNet-1K 权重，冻结骨干并建立新的分类头。"""
    if patch_size != 16:
        raise ValueError("真实 ViT_B_16 权重的卷积 Patch 投影要求 patch_size=16")
    if pretrained and image_size != 224:
        raise ValueError("IMAGENET1K_V1 权重要求 image_size=224")
    weights = ViT_B_16_Weights.IMAGENET1K_V1 if pretrained else None
    model = vit_b_16(weights=weights, image_size=image_size)
    hidden_dim = model.hidden_dim
    model.heads = nn.Sequential(nn.Linear(hidden_dim, num_classes))
    for parameter in model.parameters():
        parameter.requires_grad = False
    for parameter in model.heads.parameters():
        parameter.requires_grad = True
    return model, weights


def model_without_pretrained_weights(config: dict[str, Any]) -> nn.Module:
    """按检查点配置创建空白骨干，用于加载已保存的完整参数。"""
    model, _ = create_model(
        num_classes=len(config["classes"]),
        image_size=config.get("image_size", 224),
        patch_size=config.get("patch_size", 16),
        pretrained=False,
    )
    return model


def prepare_training(model: nn.Module) -> None:
    """分类头进入训练模式，冻结骨干保持评估模式。"""
    model.train()
    model.conv_proj.eval()
    model.encoder.eval()


def optimizer_for_head(model: nn.Module, learning_rate: float, weight_decay: float = 0.0) -> torch.optim.Optimizer:
    """仅优化分类头参数。"""
    parameters = [parameter for parameter in model.heads.parameters() if parameter.requires_grad]
    if not parameters:
        raise ValueError("分类头没有可训练参数")
    return torch.optim.AdamW(parameters, lr=learning_rate, weight_decay=weight_decay)


def save_checkpoint(
    path: str | Path,
    model: nn.Module,
    config: dict[str, Any],
    epoch: int,
    validation_f1: float,
) -> None:
    """保存完整模型参数、实验配置和最佳 epoch。"""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "format_version": 1,
        "state_dict": model.state_dict(),
        "config": config,
        "epoch": epoch,
        "validation_macro_f1": validation_f1,
    }
    torch.save(checkpoint, destination)


def load_checkpoint(path: str | Path, device: torch.device | str = "cpu") -> tuple[nn.Module, dict[str, Any]]:
    """从本地检查点恢复模型，不访问权重下载地址。"""
    checkpoint = torch.load(Path(path), map_location=device, weights_only=True)
    if checkpoint.get("format_version") != 1:
        raise ValueError("无法识别的模型检查点格式")
    config = checkpoint["config"]
    model = model_without_pretrained_weights(config)
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device)
    model.eval()
    return model, checkpoint
