import argparse
import json
import random
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch

from .callbacks import EpisodeEvaluationCallback
from .envs import make_train_env
from .evaluate import evaluate_model
from .io_utils import write_json
from .models import create_model, load_model


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "default.json"


def load_config(path):
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def environment_config(config, short_name):
    for environment in config["environments"]:
        if environment["short"] == short_name:
            return environment
    raise ValueError(f"未知环境: {short_name}")


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def package_versions():
    names = ("gymnasium", "minigrid", "stable-baselines3", "torch", "numpy", "moviepy")
    return {name: version(name) for name in names}


def run_experiment(config, profile_name, algorithm, environment_name, reward_scheme,
                   seed, output_root):
    profile = config["profiles"][profile_name]
    environment = environment_config(config, environment_name)
    reward_parameters = config["reward_parameters"]
    evaluation_config = config["evaluation"]
    validation_seed_end = evaluation_config["validation_seed_offset"] + evaluation_config["episodes"]
    if evaluation_config["test_seed_offset"] < validation_seed_end:
        raise ValueError("测试地图种子必须与验证地图种子集合不重叠")
    model_parameters = dict(config["models"][algorithm])
    model_parameters.update(profile["model_overrides"].get(algorithm, {}))
    timesteps = profile["timesteps"][environment_name]
    features_dim = config["policy"]["features_dim"]

    seed_everything(seed)
    run_id = f"{algorithm.lower()}_{environment_name}_{reward_scheme}_seed{seed}"
    run_dir = Path(output_root) / run_id
    if run_dir.exists():
        raise FileExistsError(f"输出目录已存在，请保留原实验或修改输出目录: {run_dir}")
    run_dir.mkdir(parents=True)

    train_env = make_train_env(
        environment["id"],
        reward_scheme,
        environment["max_steps"],
        profile["n_envs"],
        model_parameters["gamma"],
        reward_parameters["step_cost"],
        reward_parameters["potential_scale"],
    )
    train_env.seed(seed)
    started = time.perf_counter()
    try:
        model = create_model(algorithm, train_env, model_parameters, features_dim, seed)
        callback = EpisodeEvaluationCallback(
            environment["id"],
            environment["max_steps"],
            run_dir,
            profile["eval_freq"],
            config["evaluation"]["episodes"],
            config["evaluation"]["validation_seed_offset"],
        )
        model.learn(total_timesteps=timesteps, callback=callback)
        model.save(run_dir / "final_model.zip")
        best_path = callback.best_model_path
        best_model = load_model(algorithm, best_path) if best_path else model
        summary = evaluate_model(
            best_model,
            environment["id"],
            environment["max_steps"],
            n_episodes=config["evaluation"]["episodes"],
            seed_offset=config["evaluation"]["test_seed_offset"],
            output_csv=run_dir / "evaluation.csv",
            replay_dir=run_dir / "replays",
            failure_limit=config["evaluation"]["failure_videos"],
            success_limit=config["evaluation"]["success_videos"],
            video_fps=config["evaluation"]["video_fps"],
        )
    finally:
        train_env.close()

    elapsed = time.perf_counter() - started
    metadata = {
        "run_id": run_id,
        "algorithm": algorithm,
        "environment": environment,
        "reward_scheme": reward_scheme,
        "seed": seed,
        "profile": profile_name,
        "requested_timesteps": timesteps,
        "actual_timesteps": int(model.num_timesteps),
        "n_envs": profile["n_envs"],
        "eval_freq": profile["eval_freq"],
        "validation_seeds": [
            config["evaluation"]["validation_seed_offset"] + index
            for index in range(config["evaluation"]["episodes"])
        ],
        "test_seeds": [
            config["evaluation"]["test_seed_offset"] + index
            for index in range(config["evaluation"]["episodes"])
        ],
        "model_parameters": model_parameters,
        "reward_parameters": reward_parameters,
        "features_dim": features_dim,
        "final_evaluation": summary,
        "best_periodic_score": list(callback.best_score),
        "elapsed_seconds": elapsed,
        "package_versions": package_versions(),
    }
    write_json(run_dir / "run_metadata.json", metadata)
    print(json.dumps({"run_id": run_id, "output": str(run_dir), "evaluation": summary}, ensure_ascii=False))
    return run_dir, summary


def build_parser():
    parser = argparse.ArgumentParser(description="训练并评估 MiniGrid PPO/DQN 智能体")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--algorithm", choices=("PPO", "DQN"))
    parser.add_argument("--env", choices=("empty", "doorkey"), dest="environment")
    parser.add_argument("--reward", choices=("sparse", "step_penalty", "potential"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT.parents[1] / "runs" / "minigrid")
    parser.add_argument("--suite", action="store_true")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(args.config)
    if args.suite:
        if any((args.algorithm, args.environment, args.reward, args.seed is not None)):
            parser.error("--suite 不能与单项筛选参数同时使用")
        experiments = [
            (algorithm, environment["short"], reward, seed)
            for algorithm in config["algorithms"]
            for environment in config["environments"]
            for reward in config["rewards"]
            for seed in config["seeds"]
        ]
    else:
        if not all((args.algorithm, args.environment, args.reward, args.seed is not None)):
            parser.error("单项训练必须提供 --algorithm、--env、--reward、--seed")
        experiments = [(args.algorithm, args.environment, args.reward, args.seed)]

    for algorithm, environment, reward, seed in experiments:
        run_experiment(config, args.profile, algorithm, environment, reward, seed, args.output)


if __name__ == "__main__":
    main()
