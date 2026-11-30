import argparse
import csv
import json
from pathlib import Path
import time

import torch
from torch import nn
from torch.utils.data import DataLoader

from .config import LabConfig, load_config, set_seed
from .data import apply_training_occlusion, build_datasets, build_loader
from .metrics import compute_metrics
from .model import create_model, optimizer_for_head, prepare_training, save_checkpoint


def run_epoch(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    config: LabConfig,
    optimizer: torch.optim.Optimizer | None = None,
    epoch: int = 0,
    occlusion_augment: bool = False,
) -> tuple[float, float, float]:
    """执行一个训练或验证 epoch，返回 loss、accuracy、macro F1。"""
    training = optimizer is not None
    if training:
        prepare_training(model)
    else:
        model.eval()
    total_loss = 0.0
    total_samples = 0
    all_targets, all_predictions = [], []
    with torch.set_grad_enabled(training):
        for batch_index, (images, targets, _) in enumerate(loader):
            images = images.to(device)
            targets = targets.to(device)
            if training and occlusion_augment:
                images = apply_training_occlusion(images, epoch, batch_index, config)
            logits = model(images)
            loss = criterion(logits, targets)
            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
            batch_size = targets.shape[0]
            total_loss += loss.item() * batch_size
            total_samples += batch_size
            all_targets.extend(targets.detach().cpu().tolist())
            all_predictions.extend(logits.detach().argmax(dim=1).cpu().tolist())
    metrics = compute_metrics(all_targets, all_predictions, list(config.classes))
    return total_loss / total_samples, metrics.accuracy, metrics.macro_f1


def train_model(
    config: LabConfig,
    data_dir: str | Path | None,
    output_dir: str | Path,
    occlusion_augment: bool,
    device_name: str | None = None,
    epochs: int | None = None,
    batch_size: int | None = None,
    learning_rate: float | None = None,
) -> tuple[Path, dict]:
    """完成训练、保存最佳模型，并从磁盘重新加载后评估。"""
    device = torch.device(device_name or ("cuda" if torch.cuda.is_available() else "cpu"))
    set_seed(config.seed)
    torch.use_deterministic_algorithms(True)
    epochs = epochs or config.epochs
    batch_size = batch_size or config.batch_size
    learning_rate = learning_rate or config.learning_rate
    if epochs < 1 or batch_size < 1:
        raise ValueError("epochs 和 batch_size 必须为正整数")
    run_dir = Path(output_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    config.batch_size = batch_size
    train_set, val_set, test_set, label_map = build_datasets(config, data_dir)
    train_loader = build_loader(train_set, label_map, config, shuffle=True)
    val_loader = build_loader(val_set, label_map, config)
    model, weights = create_model(len(config.classes), config.image_size, config.patch_size, pretrained=True)
    model.to(device)
    optimizer = optimizer_for_head(model, learning_rate, config.weight_decay)
    criterion = nn.CrossEntropyLoss()
    checkpoint_path = run_dir / "best_model.pt"
    history: list[dict] = []
    best_f1 = -1.0
    best_epoch = 0
    print(f"设备: {device}; 权重: {weights.name}; 训练样本: {len(train_set)}; 验证样本: {len(val_set)}")
    for epoch in range(1, epochs + 1):
        started = time.perf_counter()
        train_loss, train_accuracy, train_f1 = run_epoch(
            model, train_loader, criterion, device, config, optimizer, epoch - 1, occlusion_augment,
        )
        val_loss, val_accuracy, val_f1 = run_epoch(model, val_loader, criterion, device, config)
        row = {
            "epoch": epoch,
            "train_loss": train_loss,
            "train_accuracy": train_accuracy,
            "train_macro_f1": train_f1,
            "val_loss": val_loss,
            "val_accuracy": val_accuracy,
            "val_macro_f1": val_f1,
            "learning_rate": learning_rate,
            "seconds": time.perf_counter() - started,
        }
        history.append(row)
        print(f"epoch {epoch}: train_acc={train_accuracy:.4f}, val_acc={val_accuracy:.4f}, val_f1={val_f1:.4f}")
        if val_f1 > best_f1:
            best_f1 = val_f1
            best_epoch = epoch
            save_checkpoint(checkpoint_path, model, config.to_dict(), epoch, val_f1)
    with (run_dir / "training_history.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(history[0]))
        writer.writeheader()
        writer.writerows(history)
    summary = {
        "profile": config.profile,
        "classes": list(config.classes),
        "device": str(device),
        "weights": weights.name,
        "pretrained_weight_url": weights.url,
        "frozen_backbone": True,
        "trainable_parameters": sum(parameter.numel() for parameter in model.heads.parameters()),
        "total_parameters": sum(parameter.numel() for parameter in model.parameters()),
        "train_samples": len(train_set),
        "validation_samples": len(val_set),
        "test_samples": len(test_set),
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "occlusion_augment": occlusion_augment,
        "occlusion_probability": config.occlusion_probability if occlusion_augment else 0.0,
        "best_epoch": best_epoch,
        "best_validation_macro_f1": best_f1,
        "config": config.to_dict(),
        "history": history,
    }
    with (run_dir / "run_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    from .evaluate import evaluate_checkpoint
    evaluate_checkpoint(
        checkpoint_path=checkpoint_path,
        profile=config.profile,
        data_dir=data_dir,
        output_dir=run_dir / "evaluation",
        device_name=str(device),
    )
    return checkpoint_path, summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="训练冻结骨干的 ViT 分类头")
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--config", default=None, help="自定义 JSON 配置路径")
    parser.add_argument("--data-dir", default=None, help="本地 CIFAR-10 数据目录")
    parser.add_argument("--output-dir", default=None, help="实验输出目录")
    parser.add_argument("--seed", type=int, default=None, help="覆盖配置中的训练随机种子")
    parser.add_argument("--occlusion-augment", action="store_true", help="训练时加入 Patch 遮挡增强")
    parser.add_argument("--device", default=None, help="例如 cpu 或 cuda:0")
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--learning-rate", type=float, default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.profile, args.config, args.data_dir)
    if args.seed is not None:
        if args.seed < 0:
            raise ValueError("seed 不能为负数")
        config.seed = args.seed
    default_name = f"{args.profile}_augment" if args.occlusion_augment else args.profile
    output = args.output_dir or Path(__file__).resolve().parents[1] / "runs" / default_name
    train_model(
        config, args.data_dir, output, args.occlusion_augment,
        args.device, args.epochs, args.batch_size, args.learning_rate,
    )


if __name__ == "__main__":
    main()
