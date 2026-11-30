import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch

from .config import CONDITIONS, LabConfig, config_from_saved
from .data import build_datasets, build_loader
from .metrics import compute_metrics, metrics_to_dict
from .model import load_checkpoint
from .occlusion import apply_occlusion, make_grid_images, occluded_patch_count


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("CSV 输出不能为空")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _condition_seed(base_seed: int, condition_index: int) -> int:
    return base_seed + condition_index * 1_000_003


def collect_predictions(
    model: torch.nn.Module,
    loader,
    config: LabConfig,
    device: torch.device,
) -> tuple[list[dict], dict[str, list[dict]]]:
    """逐条件推理，保证三种条件使用完全相同的图片与顺序。"""
    all_records: list[dict] = []
    by_condition: dict[str, list[dict]] = {}
    model.eval()
    for condition_index, (condition, ratio) in enumerate(CONDITIONS):
        condition_records = []
        seed = _condition_seed(config.occlusion_seed, condition_index)
        sample_order = 0
        with torch.inference_mode():
            for images, targets, original_indices in loader:
                images = images.to(device)
                if ratio:
                    images, masks = apply_occlusion(images, config.patch_size, ratio, seed + sample_order)
                    occluded_counts = masks.flatten(1).sum(dim=1).cpu().tolist()
                    # masks 是按 Patch 重复后的像素掩码，换算回 Patch 数量。
                    patch_area = config.patch_size ** 2
                    occluded_counts = [int(count // patch_area) for count in occluded_counts]
                else:
                    occluded_counts = [0] * images.shape[0]
                probabilities = model(images).softmax(dim=1)
                predictions = probabilities.argmax(dim=1)
                for offset in range(images.shape[0]):
                    target = int(targets[offset])
                    prediction = int(predictions[offset])
                    condition_records.append({
                        "condition": condition,
                        "occlusion_ratio": ratio,
                        "occlusion_seed": seed,
                        "sample_order": sample_order,
                        "sample_id": int(original_indices[offset]),
                        "true_index": target,
                        "true_label": config.classes[target],
                        "pred_index": prediction,
                        "pred_label": config.classes[prediction],
                        "confidence": float(probabilities[offset, prediction]),
                        "correct": int(prediction == target),
                        "occluded_patches": int(occluded_counts[offset]),
                        "total_patches": config.num_patches,
                    })
                    sample_order += 1
        by_condition[condition] = condition_records
        all_records.extend(condition_records)
    return all_records, by_condition


def _plot_confusion(matrix: list[list[int]], classes: list[str], condition: str, path: Path) -> None:
    figure, axis = plt.subplots(figsize=(7, 6))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks(range(len(classes)), classes, rotation=35, ha="right")
    axis.set_yticks(range(len(classes)), classes)
    axis.set_xlabel("Predicted class")
    axis.set_ylabel("True class")
    axis.set_title(f"Confusion matrix: {condition}")
    for row in range(len(classes)):
        for column in range(len(classes)):
            axis.text(column, row, str(matrix[row][column]), ha="center", va="center",
                      color="white" if matrix[row][column] > max(map(max, matrix)) * 0.55 else "black")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


def select_typical_cases(by_condition: dict[str, list[dict]], limit: int = 3) -> list[dict]:
    """优先选择稳定正确、10% 遮挡出错、30% 遮挡出错的真实样本。"""
    clear = {row["sample_id"]: row for row in by_condition["clear"]}
    ten = {row["sample_id"]: row for row in by_condition["occlusion_10"]}
    thirty = {row["sample_id"]: row for row in by_condition["occlusion_30"]}
    rules = [
        ("stable_correct", lambda item: item[1]["correct"] and item[2]["correct"] and item[3]["correct"]),
        ("error_at_10_percent", lambda item: item[1]["correct"] and not item[2]["correct"]),
        ("error_at_30_percent", lambda item: item[1]["correct"] and item[2]["correct"] and not item[3]["correct"]),
        ("clear_error", lambda item: not item[1]["correct"]),
    ]
    selected: list[dict] = []
    used: set[int] = set()
    for reason, predicate in rules:
        for sample_id in clear:
            item = (sample_id, clear[sample_id], ten[sample_id], thirty[sample_id])
            if sample_id not in used and predicate(item):
                selected.append({
                    "sample_id": sample_id,
                    "sample_order": clear[sample_id]["sample_order"],
                    "reason": reason,
                })
                used.add(sample_id)
                if len(selected) >= limit:
                    return selected
    return selected


def save_typical_collage(
    selected: list[dict],
    by_condition: dict[str, list[dict]],
    test_set,
    config: LabConfig,
    output_dir: Path,
) -> None:
    """将同一图片的三种条件并列展示，并标注真实类别与预测结果。"""
    if not selected:
        raise ValueError("没有可用于拼图的测试样本")
    records = {condition: {row["sample_id"]: row for row in rows} for condition, rows in by_condition.items()}
    positions = {item["sample_id"]: item["sample_order"] for item in selected}
    figure, axes = plt.subplots(len(selected), len(CONDITIONS), figsize=(11, 3.5 * len(selected)))
    if len(selected) == 1:
        axes = axes.reshape(1, -1)
    for row_index, item in enumerate(selected):
        sample_id = item["sample_id"]
        normalized, _, original_index = test_set[item["sample_order"]]
        if original_index != sample_id:
            raise RuntimeError("测试集顺序与预测记录不一致")
        for column_index, (condition, ratio) in enumerate(CONDITIONS):
            image = normalized.unsqueeze(0)
            seed = _condition_seed(config.occlusion_seed, column_index) + positions[sample_id]
            if ratio:
                image, _ = apply_occlusion(image, config.patch_size, ratio, seed)
            display = make_grid_images(image, config.patch_size)[0].permute(1, 2, 0).numpy()
            axis = axes[row_index, column_index]
            axis.imshow(display)
            axis.set_xticks([])
            axis.set_yticks([])
            prediction = records[condition][sample_id]
            title = f"{condition}: true={prediction['true_label']}\npred={prediction['pred_label']} ({prediction['confidence']:.2%})"
            axis.set_title(title, fontsize=9)
            if column_index == 0:
                axis.set_ylabel(item["reason"], fontsize=9)
    figure.suptitle("Same CIFAR-10 samples under three occlusion conditions", fontsize=13)
    figure.tight_layout()
    figure.savefig(output_dir / "typical_cases.png", dpi=160)
    plt.close(figure)
    _write_csv(output_dir / "typical_cases.csv", selected)


def evaluate_checkpoint(
    checkpoint_path: str | Path,
    profile: str = "smoke",
    data_dir: str | Path | None = None,
    output_dir: str | Path | None = None,
    device_name: str | None = None,
) -> dict:
    """加载检查点，输出逐样本、逐类、汇总指标和典型案例。"""
    device = torch.device(device_name or ("cuda" if torch.cuda.is_available() else "cpu"))
    model, checkpoint = load_checkpoint(checkpoint_path, device)
    config = config_from_saved(checkpoint["config"], profile)
    _, _, test_set, label_map = build_datasets(config, data_dir)
    test_loader = build_loader(test_set, label_map, config)
    records, by_condition = collect_predictions(model, test_loader, config, device)
    destination = Path(output_dir) if output_dir else Path(checkpoint_path).parent / "evaluation"
    destination.mkdir(parents=True, exist_ok=True)
    summary_rows, class_rows, condition_results = [], [], {}
    for condition_index, (condition, ratio) in enumerate(CONDITIONS):
        rows = by_condition[condition]
        result = compute_metrics([row["true_index"] for row in rows], [row["pred_index"] for row in rows], list(config.classes))
        result_dict = metrics_to_dict(result)
        result_dict["occlusion_ratio"] = ratio
        result_dict["occlusion_seed"] = _condition_seed(config.occlusion_seed, condition_index)
        result_dict["occluded_patches_per_image"] = occluded_patch_count(config.num_patches, ratio)
        condition_results[condition] = result_dict
        summary_rows.append({
            "condition": condition,
            "occlusion_ratio": ratio,
            "accuracy": result.accuracy,
            "macro_precision": result.macro_precision,
            "macro_recall": result.macro_recall,
            "macro_f1": result.macro_f1,
            "support": result.support,
            "occluded_patches_per_image": result_dict["occluded_patches_per_image"],
            "total_patches": config.num_patches,
            "occlusion_seed": result_dict["occlusion_seed"],
        })
        for class_result in result.per_class:
            class_rows.append({"condition": condition, **class_result})
        _plot_confusion(result.confusion_matrix, list(config.classes), condition, destination / f"confusion_{condition}.png")
    _write_csv(destination / "occlusion_accuracy.csv", summary_rows)
    _write_csv(destination / "per_class_metrics.csv", class_rows)
    _write_csv(destination / "sample_predictions.csv", records)
    selected = select_typical_cases(by_condition)
    save_typical_collage(selected, by_condition, test_set, config, destination)
    report = {
        "checkpoint": str(Path(checkpoint_path).resolve()),
        "loaded_from_disk": True,
        "profile": profile,
        "classes": list(config.classes),
        "config": config.to_dict(),
        "conditions": condition_results,
        "typical_cases": selected,
    }
    with (destination / "evaluation.json").open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    for row in summary_rows:
        print(f"{row['condition']}: accuracy={row['accuracy']:.4f}, macro_f1={row['macro_f1']:.4f}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="评估 ViT 在三种遮挡条件下的表现")
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--device", default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    evaluate_checkpoint(args.checkpoint, args.profile, args.data_dir, args.output_dir, args.device)


if __name__ == "__main__":
    main()
