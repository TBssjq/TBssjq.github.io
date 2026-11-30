from dataclasses import dataclass

import torch


@dataclass
class MetricResult:
    accuracy: float
    macro_precision: float
    macro_recall: float
    macro_f1: float
    confusion_matrix: list[list[int]]
    per_class: list[dict[str, float | int | str]]
    support: int


def _safe_divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def compute_metrics(
    targets: list[int] | torch.Tensor,
    predictions: list[int] | torch.Tensor,
    class_names: list[str] | tuple[str, ...],
) -> MetricResult:
    """计算 accuracy、macro P/R/F1、逐类指标和混淆矩阵。"""
    if isinstance(targets, torch.Tensor):
        targets = targets.detach().cpu().tolist()
    if isinstance(predictions, torch.Tensor):
        predictions = predictions.detach().cpu().tolist()
    if len(targets) != len(predictions):
        raise ValueError("targets 和 predictions 的长度必须一致")
    if not targets:
        raise ValueError("测试样本不能为空")
    count = len(class_names)
    if any(label < 0 or label >= count for label in [*targets, *predictions]):
        raise ValueError("类别索引超出 class_names 范围")
    matrix = [[0 for _ in range(count)] for _ in range(count)]
    for target, prediction in zip(targets, predictions):
        matrix[target][prediction] += 1
    per_class = []
    precisions, recalls, f1_scores = [], [], []
    for index, name in enumerate(class_names):
        true_positive = matrix[index][index]
        false_positive = sum(matrix[row][index] for row in range(count)) - true_positive
        false_negative = sum(matrix[index]) - true_positive
        support = sum(matrix[index])
        precision = _safe_divide(true_positive, true_positive + false_positive)
        recall = _safe_divide(true_positive, true_positive + false_negative)
        f1 = _safe_divide(2 * precision * recall, precision + recall)
        precisions.append(precision)
        recalls.append(recall)
        f1_scores.append(f1)
        per_class.append({
            "class": name,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": support,
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
        })
    correct = sum(matrix[index][index] for index in range(count))
    return MetricResult(
        accuracy=correct / len(targets),
        macro_precision=sum(precisions) / count,
        macro_recall=sum(recalls) / count,
        macro_f1=sum(f1_scores) / count,
        confusion_matrix=matrix,
        per_class=per_class,
        support=len(targets),
    )


def metrics_to_dict(result: MetricResult) -> dict:
    """转换为可以写入 JSON 的字典。"""
    return {
        "accuracy": result.accuracy,
        "macro_precision": result.macro_precision,
        "macro_recall": result.macro_recall,
        "macro_f1": result.macro_f1,
        "support": result.support,
        "confusion_matrix": result.confusion_matrix,
        "per_class": result.per_class,
    }
