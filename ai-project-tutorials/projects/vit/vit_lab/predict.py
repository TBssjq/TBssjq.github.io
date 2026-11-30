import argparse
import csv
import json
from pathlib import Path

from PIL import Image
import torch

from .config import config_from_saved
from .data import build_transforms
from .model import load_checkpoint
from .occlusion import apply_occlusion, occluded_patch_count


def predict_images(
    checkpoint_path: str | Path,
    image_paths: list[str | Path],
    device_name: str | None = None,
    occlusion_ratio: float = 0.0,
    occlusion_seed: int = 2026,
) -> list[dict]:
    """返回每张图片的类别概率，概率按照 softmax 归一化。"""
    if not image_paths:
        raise ValueError("至少需要一张图片")
    if occlusion_ratio not in (0.0, 0.1, 0.3):
        raise ValueError("遮挡比例必须为 0、0.1 或 0.3")
    device = torch.device(device_name or ("cuda" if torch.cuda.is_available() else "cpu"))
    model, checkpoint = load_checkpoint(checkpoint_path, device)
    config = config_from_saved(checkpoint["config"], checkpoint["config"].get("profile", "smoke"))
    transform = build_transforms(config, train=False)
    images = []
    for image_path in image_paths:
        with Image.open(image_path) as source:
            images.append(transform(source.convert("RGB")))
    batch = torch.stack(images).to(device)
    if occlusion_ratio:
        batch, _ = apply_occlusion(batch, config.patch_size, occlusion_ratio, occlusion_seed)
    with torch.inference_mode():
        probabilities = model(batch).softmax(dim=1).cpu()
    results = []
    for index, image_path in enumerate(image_paths):
        row_probabilities = probabilities[index]
        prediction = int(row_probabilities.argmax())
        results.append({
            "image": str(Path(image_path).resolve()),
            "occlusion_ratio": occlusion_ratio,
            "occlusion_seed": occlusion_seed,
            "occluded_patches": occluded_patch_count(config.num_patches, occlusion_ratio),
            "total_patches": config.num_patches,
            "predicted_label": config.classes[prediction],
            "predicted_index": prediction,
            "confidence": float(row_probabilities[prediction]),
            "probabilities": {name: float(row_probabilities[label]) for label, name in enumerate(config.classes)},
        })
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="使用 ViT 检查点预测本地图片")
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("images", nargs="+", help="一张或多张图片路径")
    parser.add_argument("--device", default=None)
    parser.add_argument("--occlusion", type=float, choices=(0.0, 0.1, 0.3), default=0.0)
    parser.add_argument("--occlusion-seed", type=int, default=2026)
    parser.add_argument("--output", default=None, help="将完整 JSON 结果保存到指定路径")
    parser.add_argument("--csv", default=None, help="将预测摘要保存到 CSV")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    results = predict_images(
        args.checkpoint, args.images, args.device, args.occlusion, args.occlusion_seed,
    )
    text = json.dumps(results, ensure_ascii=False, indent=2)
    print(text)
    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text + "\n", encoding="utf-8")
    if args.csv:
        destination = Path(args.csv)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["image", "predicted_label", "predicted_index", "confidence"])
            writer.writeheader()
            writer.writerows([{key: row[key] for key in writer.fieldnames} for row in results])


if __name__ == "__main__":
    main()
