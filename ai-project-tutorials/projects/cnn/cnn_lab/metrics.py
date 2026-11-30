import csv
import json
from pathlib import Path
from typing import Any, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch


def confusion_matrix(
    targets: Sequence[int],
    predictions: Sequence[int],
    num_classes: int,
) -> np.ndarray:
    target_array = np.asarray(targets, dtype=np.int64)
    prediction_array = np.asarray(predictions, dtype=np.int64)
    if target_array.ndim != 1 or prediction_array.ndim != 1:
        raise ValueError("targets 与 predictions 必须为一维序列")
    if target_array.shape != prediction_array.shape:
        raise ValueError("targets 与 predictions 的长度必须一致")
    if target_array.size == 0:
        raise ValueError("评估样本不能为空")
    if np.any(target_array < 0) or np.any(target_array >= num_classes):
        raise ValueError("真实类别索引超出范围")
    if np.any(prediction_array < 0) or np.any(prediction_array >= num_classes):
        raise ValueError("预测类别索引超出范围")
    matrix = np.zeros((num_classes, num_classes), dtype=np.int64)
    np.add.at(matrix, (target_array, prediction_array), 1)
    return matrix


def compute_classification_metrics(
    targets: Sequence[int],
    predictions: Sequence[int],
    class_names: Sequence[str],
) -> tuple[dict[str, Any], np.ndarray]:
    num_classes = len(class_names)
    matrix = confusion_matrix(targets, predictions, num_classes)
    support = matrix.sum(axis=1)
    predicted_count = matrix.sum(axis=0)
    true_positive = np.diag(matrix)
    precision = np.divide(
        true_positive,
        predicted_count,
        out=np.zeros(num_classes, dtype=np.float64),
        where=predicted_count > 0,
    )
    recall = np.divide(
        true_positive,
        support,
        out=np.zeros(num_classes, dtype=np.float64),
        where=support > 0,
    )
    f1 = np.divide(
        2 * precision * recall,
        precision + recall,
        out=np.zeros(num_classes, dtype=np.float64),
        where=(precision + recall) > 0,
    )
    per_class = []
    for index, class_name in enumerate(class_names):
        per_class.append(
            {
                "class_index": index,
                "class_name": class_name,
                "support": int(support[index]),
                "predicted_count": int(predicted_count[index]),
                "true_positive": int(true_positive[index]),
                "precision": float(precision[index]),
                "recall": float(recall[index]),
                "f1": float(f1[index]),
                "accuracy": float(recall[index]),
            }
        )
    total = int(support.sum())
    metrics = {
        "sample_count": total,
        "correct_count": int(true_positive.sum()),
        "accuracy": float(true_positive.sum() / total),
        "macro_precision": float(precision.mean()),
        "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "weighted_precision": float(np.average(precision, weights=support)),
        "weighted_recall": float(np.average(recall, weights=support)),
        "weighted_f1": float(np.average(f1, weights=support)),
        "per_class": per_class,
    }
    return metrics, matrix


def write_json(path: str | Path, document: dict[str, Any]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def write_history_csv(path: str | Path, history: Sequence[dict[str, Any]]) -> None:
    if not history:
        raise ValueError("history 不能为空")
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(history[0])
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(history)


def write_per_class_csv(path: str | Path, per_class: Sequence[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "class_index",
        "class_name",
        "support",
        "predicted_count",
        "true_positive",
        "precision",
        "recall",
        "f1",
        "accuracy",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in per_class:
            writer.writerow({key: row[key] for key in fieldnames})


def write_predictions_csv(
    path: str | Path,
    targets: Sequence[int],
    predictions: Sequence[int],
    confidences: Sequence[float],
    class_names: Sequence[str],
) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["evaluation_index", "true_label", "predicted_label", "confidence"])
        for index, (target, prediction, confidence) in enumerate(
            zip(targets, predictions, confidences, strict=True)
        ):
            writer.writerow(
                [index, class_names[int(target)], class_names[int(prediction)], f"{confidence:.8f}"]
            )


def plot_training_curves(path: str | Path, history: Sequence[dict[str, Any]]) -> None:
    if not history:
        raise ValueError("history 不能为空")
    epochs = [row["epoch"] for row in history]
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].plot(epochs, [row["train_loss"] for row in history], marker="o", label="train")
    axes[0].plot(epochs, [row["validation_loss"] for row in history], marker="o", label="validation")
    axes[0].set_title("Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Cross-entropy loss")
    axes[0].grid(alpha=0.3)
    axes[0].legend()

    axes[1].plot(epochs, [row["train_accuracy"] for row in history], marker="o", label="train")
    axes[1].plot(epochs, [row["validation_accuracy"] for row in history], marker="o", label="validation")
    axes[1].set_title("Accuracy")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy")
    axes[1].set_ylim(0, 1)
    axes[1].grid(alpha=0.3)
    axes[1].legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=160)
    plt.close(figure)


def plot_confusion_matrix(
    path: str | Path,
    matrix: np.ndarray,
    class_names: Sequence[str],
) -> None:
    if matrix.shape != (len(class_names), len(class_names)):
        raise ValueError("混淆矩阵形状与类别数量不一致")
    support = matrix.sum(axis=1)
    row_percentage = np.divide(
        matrix,
        support[:, None],
        out=np.zeros(matrix.shape, dtype=np.float64),
        where=support[:, None] > 0,
    )
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure, axis = plt.subplots(figsize=(11, 9))
    image = axis.imshow(row_percentage, cmap="Blues", vmin=0, vmax=1)
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            color = "white" if row_percentage[row, column] > 0.5 else "black"
            axis.text(
                column,
                row,
                f"{matrix[row, column]}\n{row_percentage[row, column]:.0%}",
                ha="center",
                va="center",
                fontsize=7,
                color=color,
            )
    axis.set_xticks(range(len(class_names)), labels=class_names, rotation=45, ha="right")
    axis.set_yticks(range(len(class_names)), labels=class_names)
    axis.set_xlabel("Predicted class")
    axis.set_ylabel("True class")
    axis.set_title("CIFAR-10 confusion matrix: count and row percentage")
    colorbar = figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    colorbar.set_label("Row percentage")
    figure.tight_layout()
    figure.savefig(output_path, dpi=180)
    plt.close(figure)


def tensor_to_list(tensor: torch.Tensor) -> list:
    return tensor.detach().cpu().tolist()
