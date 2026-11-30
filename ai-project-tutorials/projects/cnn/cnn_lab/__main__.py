import argparse
import json

from . import __version__
from .evaluate import build_parser as build_evaluate_parser
from .evaluate import evaluate_checkpoint, resolve_device
from .metrics import write_json
from .predict import build_parser as build_predict_parser
from .predict import predict_image
from .train import build_parser as build_train_parser
from .train import train_experiment


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cnn_lab", description="CIFAR-10 CNN 分类实验")
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("train", parents=[build_train_parser()], add_help=False)
    subparsers.add_parser("evaluate", parents=[build_evaluate_parser()], add_help=False)
    subparsers.add_parser("predict", parents=[build_predict_parser()], add_help=False)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "train":
        _, result = train_experiment(args)
    elif args.command == "evaluate":
        result = evaluate_checkpoint(args)
    elif args.command == "predict":
        device = resolve_device(args.device)
        result = predict_image(args.checkpoint, args.image, device, args.top_k)
        write_json(args.output_dir / "prediction.json", result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
