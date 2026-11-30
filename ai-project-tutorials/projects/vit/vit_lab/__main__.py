import argparse
import sys

from .evaluate import main as evaluate_main
from .predict import main as predict_main
from .train import main as train_main


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m vit_lab", description="ViT 分类与遮挡分析")
    parser.add_argument("command", choices=("train", "evaluate", "predict"))
    if len(sys.argv) < 2:
        parser.print_help()
        raise SystemExit(2)
    command = sys.argv[1]
    if command in {"-h", "--help"}:
        parser.print_help()
        return
    if command not in {"train", "evaluate", "predict"}:
        parser.error("命令必须为 train、evaluate 或 predict")
    handlers = {"train": train_main, "evaluate": evaluate_main, "predict": predict_main}
    sys.argv = [sys.argv[0], *sys.argv[2:]]
    handlers[command]()


if __name__ == "__main__":
    main()
