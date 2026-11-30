import argparse
from importlib.metadata import version
from pathlib import Path
from typing import Sequence

import torch
from torch import nn

from .config import DEFAULT_CONFIG_PATH, DEFAULT_DATA_ROOT, load_experiment_config
from .data import create_test_loader
from .metrics import (
    compute_classification_metrics,
    plot_confusion_matrix,
    tensor_to_list,
    write_json,
    write_per_class_csv,
    write_predictions_csv,
)
from .model import SmallCNN, load_checkpoint


def run_inference(
    model: SmallCNN,
    loader,
    device: str | torch.device,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, float]:
    model.eval()
    criterion = nn.CrossEntropyLoss(reduction="sum")
    target_parts = []
    prediction_parts = []
    confidence_parts = []
    loss_sum = 0.0
    sample_count = 0
    with torch.inference_mode():
        for images, targets in loader:
            images = images.to(device)
            targets = targets.to(device)
            logits = model(images)
            loss_sum += criterion(logits, targets).item()
            probabilities = torch.softmax(logits, dim=1)
            confidence, predictions = probabilities.max(dim=1)
            target_parts.append(targets.detach().cpu())
            prediction_parts.append(predictions.detach().cpu())
            confidence_parts.append(confidence.detach().cpu())
            sample_count += targets.numel()
    if sample_count == 0:
        raise ValueError("评估数据加载器没有样本")
    return (
        torch.cat(target_parts),
        torch.cat(prediction_parts),
        torch.cat(confidence_parts),
        loss_sum / sample_count,
    )


def evaluate_model(
    model: SmallCNN,
    loader,
    device: str | torch.device,
    class_names: Sequence[str],
    output_dir: str | Path,
) -> dict:
    targets, predictions, confidences, loss = run_inference(model, loader, device)
    metrics, matrix = compute_classification_metrics(
        tensor_to_list(targets),
        tensor_to_list(predictions),
        class_names,
    )
    output_path = Path(output_dir)
    write_per_class_csv(output_path / "per_class_metrics.csv", metrics["per_class"])
    write_predictions_csv(
        output_path / "predictions.csv",
        tensor_to_list(targets),
        tensor_to_list(predictions),
        tensor_to_list(confidences),
        class_names,
    )
    plot_confusion_matrix(output_path / "confusion_matrix.png", matrix, class_names)
    summary = {
        "loss": float(loss),
        **metrics,
        "confusion_matrix": matrix.tolist(),
        "outputs": {
            "metrics_json": "evaluation.json",
            "per_class_csv": "per_class_metrics.csv",
            "predictions_csv": "predictions.csv",
            "confusion_matrix_png": "confusion_matrix.png",
        },
    }
    write_json(output_path / "evaluation.json", summary)
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="使用最佳模型评估 CIFAR-10 官方测试集")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--profile", choices=("smoke", "full"), default="full")
    parser.add_argument("--test-limit", type=int)
    parser.add_argument("--num-workers", type=int)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--download", action=argparse.BooleanOptionalAction, default=True)
    return parser


def resolve_device(name: str) -> torch.device:
    if name == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("当前环境没有可用的 CUDA 设备")
    return torch.device(name)


def evaluate_checkpoint(args: argparse.Namespace) -> dict:
    config = load_experiment_config(
        args.config,
        args.profile,
        num_workers=args.num_workers,
    )
    device = resolve_device(args.device)
    model, metadata = load_checkpoint(args.checkpoint, device)
    test_limit = args.test_limit if args.test_limit is not None else config.test_limit
    normalization = metadata["normalization"]
    loader, sample_count = create_test_loader(
        config,
        args.data_root,
        args.download,
        normalization["mean"],
        normalization["std"],
        tuple(metadata["input_size"]),
        test_limit,
    )
    summary = evaluate_model(model, loader, device, metadata["class_names"], args.output_dir)
    summary["checkpoint"] = str(args.checkpoint)
    summary["profile"] = args.profile
    summary["test_size"] = sample_count
    summary["device"] = str(device)
    summary["package_versions"] = {
        "torch": version("torch"),
        "torchvision": version("torchvision"),
    }
    write_json(args.output_dir / "evaluation.json", summary)
    return summary


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    summary = evaluate_checkpoint(args)
    print(
        f"测试样本数: {summary['test_size']}；"
        f"测试准确率: {summary['accuracy']:.6f}；"
        f"输出目录: {args.output_dir.resolve()}"
    )


if __name__ == "__main__":
    main()
