import argparse
from pathlib import Path

import torch
from PIL import Image
from torchvision.transforms import v2

from .evaluate import resolve_device
from .metrics import write_json
from .model import load_checkpoint


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="加载已保存的 CNN 并识别单张图片")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--top-k", type=int, default=5)
    return parser


def predict_image(
    checkpoint_path: str | Path,
    image_path: str | Path,
    device: str | torch.device = "cpu",
    top_k: int = 5,
) -> dict:
    if top_k <= 0:
        raise ValueError("top_k 必须为正整数")
    model, metadata = load_checkpoint(checkpoint_path, device)
    input_size = metadata["input_size"]
    normalization = metadata["normalization"]
    transform = v2.Compose(
        [
            v2.Resize((input_size[1], input_size[2]), antialias=True),
            v2.ToImage(),
            v2.ToDtype(torch.float32, scale=True),
            v2.Normalize(normalization["mean"], normalization["std"]),
        ]
    )
    with Image.open(image_path) as image:
        image_tensor = transform(image.convert("RGB"))
    batch = image_tensor.unsqueeze(0).to(device)
    with torch.inference_mode():
        probabilities = torch.softmax(model(batch), dim=1)[0]
    values, indices = torch.topk(probabilities, k=min(top_k, probabilities.numel()))
    class_names = metadata["class_names"]
    candidates = [
        {
            "class_index": int(class_index),
            "class_name": class_names[int(class_index)],
            "probability": float(probability),
        }
        for class_index, probability in zip(indices.cpu(), values.cpu(), strict=True)
    ]
    return {
        "image_path": str(Path(image_path).resolve()),
        "model_path": str(Path(checkpoint_path).resolve()),
        "input_size": input_size,
        "device": str(device),
        "predicted_class": candidates[0]["class_name"],
        "class_index": candidates[0]["class_index"],
        "confidence": candidates[0]["probability"],
        "top_k": candidates,
    }


def main() -> None:
    args = build_parser().parse_args()
    device = resolve_device(args.device)
    result = predict_image(args.checkpoint, args.image, device, args.top_k)
    write_json(args.output_dir / "prediction.json", result)
    print(
        f"预测类别: {result['predicted_class']}；"
        f"置信度: {result['confidence']:.6f}；"
        f"输出文件: {args.output_dir / 'prediction.json'}"
    )


if __name__ == "__main__":
    main()
