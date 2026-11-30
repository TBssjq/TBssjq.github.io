import argparse
import json
import random
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .config import (
    DEFAULT_CONFIG_PATH,
    DEFAULT_DATA_ROOT,
    PROJECT_ROOT,
    load_experiment_config,
)
from .data import create_data_loaders
from .evaluate import evaluate_model, resolve_device
from .metrics import (
    plot_training_curves,
    tensor_to_list,
    write_history_csv,
    write_json,
)
from .model import SmallCNN, load_checkpoint, save_checkpoint


def seed_everything(seed: int) -> None:
    if seed < 0:
        raise ValueError("seed 不能为负数")
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def run_epoch(
    model: SmallCNN,
    loader,
    device: torch.device,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
) -> dict:
    training = optimizer is not None
    model.train(training)
    target_parts = []
    prediction_parts = []
    loss_sum = 0.0
    correct_count = 0
    sample_count = 0
    with torch.set_grad_enabled(training):
        for images, targets in loader:
            images = images.to(device)
            targets = targets.to(device)
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, targets)
            if training:
                loss.backward()
                optimizer.step()
            predictions = logits.argmax(dim=1)
            batch_size = targets.numel()
            loss_sum += loss.item() * batch_size
            correct_count += (predictions == targets).sum().item()
            sample_count += batch_size
            target_parts.append(targets.detach().cpu())
            prediction_parts.append(predictions.detach().cpu())
    if sample_count == 0:
        raise ValueError("训练或验证数据加载器没有样本")
    return {
        "loss": loss_sum / sample_count,
        "accuracy": correct_count / sample_count,
        "sample_count": sample_count,
        "targets": torch.cat(target_parts),
        "predictions": torch.cat(prediction_parts),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="训练、保存并测试 CIFAR-10 小型 CNN")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--output", type=Path, required=True, help="实验输出根目录")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--run-name", help="附加在实验目录名称前的自定义标识")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--learning-rate", type=float)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--num-workers", type=int)
    parser.add_argument("--augment", action=argparse.BooleanOptionalAction, default=None)
    dropout_group = parser.add_mutually_exclusive_group()
    dropout_group.add_argument(
        "--dropout",
        nargs="?",
        const=0.3,
        type=float,
        default=None,
        help="设置 Dropout 概率；省略数值时使用 0.3",
    )
    dropout_group.add_argument("--no-dropout", dest="dropout", action="store_const", const=0.0)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--download", action=argparse.BooleanOptionalAction, default=True)
    return parser


def train_experiment(args: argparse.Namespace) -> tuple[Path, dict]:
    config = load_experiment_config(
        args.config,
        args.profile,
        augment=args.augment,
        dropout=args.dropout,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        seed=args.seed,
        num_workers=args.num_workers,
    )
    seed_everything(config.seed)
    device = resolve_device(args.device)
    data_bundle = create_data_loaders(config, args.data_root, args.download)

    if args.run_name:
        if Path(args.run_name).name != args.run_name or args.run_name in {".", ".."}:
            raise ValueError("run_name 不能包含路径分隔符")
    dropout_label = f"{int(round(config.dropout * 100)):03d}"
    experiment_name = (
        f"{config.profile}_seed{config.seed}_aug{int(config.augment)}_dropout{dropout_label}"
    )
    if args.run_name:
        experiment_name = f"{args.run_name}_{experiment_name}"
    run_dir = Path(args.output) / experiment_name
    if run_dir.exists():
        raise FileExistsError(f"输出目录已存在，请使用新的输出目录: {run_dir}")
    run_dir.mkdir(parents=True)

    model = SmallCNN(num_classes=len(config.class_names), dropout=config.dropout).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=config.learning_rate,
        weight_decay=config.weight_decay,
    )
    started = time.perf_counter()
    history = []
    best_validation_accuracy = -1.0
    best_validation_loss = float("inf")
    best_epoch = 0

    for epoch in range(1, config.epochs + 1):
        epoch_started = time.perf_counter()
        training_result = run_epoch(model, data_bundle.train_loader, device, criterion, optimizer)
        validation_result = run_epoch(model, data_bundle.validation_loader, device, criterion)
        row = {
            "epoch": epoch,
            "train_loss": training_result["loss"],
            "train_accuracy": training_result["accuracy"],
            "validation_loss": validation_result["loss"],
            "validation_accuracy": validation_result["accuracy"],
            "learning_rate": config.learning_rate,
            "epoch_seconds": time.perf_counter() - epoch_started,
        }
        history.append(row)
        write_history_csv(run_dir / "history.csv", history)

        improved = validation_result["accuracy"] > best_validation_accuracy + 1e-12
        tied = abs(validation_result["accuracy"] - best_validation_accuracy) <= 1e-12
        if improved or (tied and validation_result["loss"] < best_validation_loss):
            best_validation_accuracy = validation_result["accuracy"]
            best_validation_loss = validation_result["loss"]
            best_epoch = epoch
            save_checkpoint(
                run_dir / "best_model.pt",
                model,
                class_names=config.class_names,
                mean=config.mean,
                std=config.std,
                input_size=config.input_size,
                training_config=config.to_dict(),
                epoch=epoch,
                metrics={
                    "train_loss": training_result["loss"],
                    "train_accuracy": training_result["accuracy"],
                    "validation_loss": validation_result["loss"],
                    "validation_accuracy": validation_result["accuracy"],
                },
            )
        print(json.dumps(row, ensure_ascii=False), flush=True)

    best_model, _ = load_checkpoint(run_dir / "best_model.pt", device)
    test_summary = evaluate_model(
        best_model,
        data_bundle.test_loader,
        device,
        config.class_names,
        run_dir,
    )
    plot_training_curves(run_dir / "training_curves.png", history)
    elapsed_seconds = time.perf_counter() - started
    metadata = {
        "status": "completed",
        "experiment_name": experiment_name,
        "output_dir": str(run_dir.resolve()),
        "device": str(device),
        "seed": config.seed,
        "profile": config.profile,
        "augment": config.augment,
        "dropout": config.dropout,
        "epochs": config.epochs,
        "best_epoch": best_epoch,
        "best_validation_accuracy": best_validation_accuracy,
        "best_validation_loss": best_validation_loss,
        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
        "training_config": config.to_dict(),
        "data_split": data_bundle.split_info,
        "test_metrics": test_summary,
        "elapsed_seconds": elapsed_seconds,
        "package_versions": {
            "torch": version("torch"),
            "torchvision": version("torchvision"),
            "numpy": version("numpy"),
            "matplotlib": version("matplotlib"),
        },
    }
    write_json(run_dir / "run_metadata.json", metadata)
    result = {
        "output_dir": str(run_dir.resolve()),
        "best_epoch": best_epoch,
        "validation_accuracy": best_validation_accuracy,
        "test_accuracy": test_summary["accuracy"],
        "elapsed_seconds": elapsed_seconds,
        "project_root": str(PROJECT_ROOT),
    }
    return run_dir, result


def main() -> None:
    args = build_parser().parse_args()
    _, result = train_experiment(args)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
