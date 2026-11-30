import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .io_utils import write_csv


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_runs(runs_dir):
    runs = []
    for metadata_path in sorted(Path(runs_dir).glob("*/run_metadata.json")):
        with metadata_path.open(encoding="utf-8") as handle:
            metadata = json.load(handle)
        run_dir = metadata_path.parent
        evaluation_path = run_dir / "evaluation.csv"
        if not evaluation_path.exists():
            continue
        metadata["run_dir"] = run_dir
        metadata["evaluation_rows"] = read_csv(evaluation_path)
        runs.append(metadata)
    if not runs:
        raise ValueError(f"没有找到完整实验结果: {runs_dir}")
    return runs


def mean_std(values):
    values = [float(value) for value in values]
    return statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def mean_std_optional(values):
    values = [value for value in values if value is not None]
    if not values:
        return None, None
    return mean_std(values)


def summarize_runs(runs):
    rows = []
    for run in runs:
        final = run["final_evaluation"]
        behavior = run["evaluation_rows"]
        total_actions = sum(int(row[name]) for row in behavior for name in (
            "left", "right", "forward", "pickup", "drop", "toggle", "done"
        ))
        action_counts = {
            name: sum(int(row[name]) for row in behavior)
            for name in ("left", "right", "forward", "pickup", "drop", "toggle", "done")
        }
        rows.append({
            "run_id": run["run_id"],
            "algorithm": run["algorithm"],
            "environment": run["environment"]["short"],
            "reward": run["reward_scheme"],
            "seed": run["seed"],
            "success_rate": final["success_rate"],
            "successful_mean_raw_return": final["successful_mean_raw_return"],
            "successful_mean_steps": final["successful_mean_steps"],
            "all_episode_mean_raw_return": final["mean_raw_return"],
            "all_episode_mean_steps": final["mean_steps"],
            "elapsed_seconds": run["elapsed_seconds"],
            "forward_ratio": action_counts["forward"] / total_actions if total_actions else 0.0,
            "toggle_ratio": action_counts["toggle"] / total_actions if total_actions else 0.0,
            "mean_unique_positions": statistics.mean(int(row["unique_positions"]) for row in behavior),
            "mean_carrying_steps": statistics.mean(int(row["carrying_steps"]) for row in behavior),
            "mean_open_door_steps": statistics.mean(int(row["open_door_steps"]) for row in behavior),
        })
    return rows


def aggregate_runs(run_rows):
    groups = defaultdict(list)
    for row in run_rows:
        groups[(row["environment"], row["algorithm"], row["reward"])].append(row)
    aggregated = []
    for (environment, algorithm, reward), rows in sorted(groups.items()):
        success_mean, success_std = mean_std(row["success_rate"] for row in rows)
        return_mean, return_std = mean_std_optional(row["successful_mean_raw_return"] for row in rows)
        steps_mean, steps_std = mean_std_optional(row["successful_mean_steps"] for row in rows)
        time_mean, _ = mean_std(row["elapsed_seconds"] for row in rows)
        aggregated.append({
            "environment": environment,
            "algorithm": algorithm,
            "reward": reward,
            "seeds": len(rows),
            "success_mean": success_mean,
            "success_std": success_std,
            "raw_return_mean": return_mean,
            "raw_return_std": return_std,
            "steps_mean": steps_mean,
            "steps_std": steps_std,
            "seconds_mean": time_mean,
        })
    return aggregated


def _group_curves(runs):
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for run in runs:
        key = (run["environment"]["short"], run["algorithm"], run["reward_scheme"])
        for row in read_csv(run["run_dir"] / "evaluations.csv"):
            grouped[key][int(row["timestep"])][run["seed"]].append(float(row["success_rate"]))
    curves = {}
    for key, timesteps in grouped.items():
        points = []
        for timestep in sorted(timesteps):
            values = [value for seed_values in timesteps[timestep].values() for value in seed_values]
            points.append((timestep, statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0))
        curves[key] = points
    return curves


def create_plots(runs, aggregated, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    environments = sorted({row["environment"] for row in aggregated})
    rewards = sorted({row["reward"] for row in aggregated})
    algorithms = sorted({row["algorithm"] for row in aggregated})
    lookup = {(row["environment"], row["algorithm"], row["reward"]): row for row in aggregated}

    for metric, title, filename in (
        ("success_mean", "Success rate", "success_comparison.png"),
        ("raw_return_mean", "Original episode return", "return_comparison.png"),
    ):
        figure, axes = plt.subplots(1, len(environments), figsize=(7 * len(environments), 5), squeeze=False)
        for axis, environment in zip(axes[0], environments):
            width = 0.8 / len(algorithms)
            for index, algorithm in enumerate(algorithms):
                values = [lookup.get((environment, algorithm, reward), {}).get(metric) for reward in rewards]
                values = [float("nan") if value is None else value for value in values]
                errors = [lookup.get((environment, algorithm, reward), {}).get(
                    "success_std" if metric == "success_mean" else "raw_return_std", 0.0
                ) for reward in rewards]
                errors = [float("nan") if value is None else value for value in errors]
                positions = [position + index * width for position in range(len(rewards))]
                axis.bar(positions, values, width=width, yerr=errors, capsize=3, label=algorithm)
            axis.set_xticks([position + 0.4 - 0.4 / len(algorithms) for position in range(len(rewards))])
            axis.set_xticklabels(rewards)
            axis.set_title(environment)
            axis.set_ylabel(title)
            axis.grid(axis="y", alpha=0.25)
            axis.legend()
        figure.tight_layout()
        figure.savefig(output_dir / filename, dpi=160)
        plt.close(figure)

    curves = _group_curves(runs)
    figure, axes = plt.subplots(1, len(environments), figsize=(7 * len(environments), 5), squeeze=False)
    for axis, environment in zip(axes[0], environments):
        for (curve_environment, algorithm, reward), points in sorted(curves.items()):
            if curve_environment != environment:
                continue
            axis.plot([point[0] for point in points], [point[1] for point in points], marker="o", label=f"{algorithm}/{reward}")
        axis.set_title(environment)
        axis.set_xlabel("Environment steps")
        axis.set_ylabel("Evaluation success rate")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(output_dir / "learning_curves.png", dpi=160)
    plt.close(figure)


def failure_feature(environment, row):
    if environment == "empty":
        return "未到达目标"
    if int(row["carrying_steps"]) == 0:
        return "没有持续携带钥匙"
    if int(row["open_door_steps"]) == 0:
        return "没有打开门"
    return "开门后未到达目标"


def _format_metric(mean_value, std_value, digits):
    if mean_value is None or std_value is None:
        return "不适用"
    return f"{mean_value:.{digits}f} ± {std_value:.{digits}f}"


def create_report(runs, run_rows, aggregated, output_path):
    seed_counts = sorted({row["seeds"] for row in aggregated})
    seed_text = "、".join(str(value) for value in seed_counts)
    episode_counts = sorted({run["final_evaluation"]["episodes"] for run in runs})
    episode_text = "、".join(str(value) for value in episode_counts)
    lines = [
        "# MiniGrid 实验报告",
        "",
        "## 实验口径",
        "",
        f"- 各算法、地图、奖励方案的训练随机种子数为 {seed_text}。",
        f"- 所有模型使用相同的 {episode_text} 个评估种子，逐回合单独重置地图。",
        "- 最终成功率以原始 MiniGrid 奖励判定，训练奖励只影响学习过程。",
        "- 原始回报与平均步数只统计成功回合，失败回合记为不适用。",
        "- 标准差为同一实验组合内各训练随机种子的样本标准差。",
        "",
        "## 汇总结果",
        "",
        "| 地图 | 算法 | 奖励方案 | 种子数 | 成功率 | 成功回合原始回报 | 成功回合平均步数 | 平均耗时（秒） |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in aggregated:
        return_text = _format_metric(row["raw_return_mean"], row["raw_return_std"], 3)
        steps_text = _format_metric(row["steps_mean"], row["steps_std"], 2)
        lines.append(
            f"| {row['environment']} | {row['algorithm']} | {row['reward']} | {row['seeds']} "
            f"| {row['success_mean']:.3f} ± {row['success_std']:.3f} "
            f"| {return_text} | {steps_text} | {row['seconds_mean']:.1f} |"
        )

    lines.extend(["", "## 行为分析", ""])
    for run in runs:
        failures = [row for row in run["evaluation_rows"] if int(row["success"]) == 0]
        if not failures:
            lines.append(f"- `{run['run_id']}`：{run['final_evaluation']['episodes']} 个评估回合全部成功。")
            continue
        features = defaultdict(int)
        for row in failures:
            features[failure_feature(run["environment"]["short"], row)] += 1
        feature_text = "、".join(f"{name} {count} 次" for name, count in sorted(features.items()))
        lines.append(f"- `{run['run_id']}`：失败行为特征为 {feature_text}。")

    lines.extend([
        "",
        "## 图表",
        "",
        "![成功率对比](success_comparison.png)",
        "",
        "![原始回报对比](return_comparison.png)",
        "",
        "![学习曲线](learning_curves.png)",
        "",
        "## 需要结合曲线补充的分析",
        "",
        "1. 比较同一算法在不同奖励方案下的最终成功率和学习速度。",
        "2. 比较 PPO 与 DQN 的样本效率、稳定性和训练耗时。",
        "3. 检查成功率高但平均步数长的模型，说明其是否存在绕路或原地动作。",
        "4. 从失败视频中选出开门失败、拿钥匙失败和绕路案例，逐帧解释观察与动作。",
        "5. 说明随机种子标准差对结论的影响，避免用单次结果下结论。",
        "",
        "## 复现信息",
        "",
        "完整参数、依赖版本、实际训练步数和评估种子保存在每次运行的 `run_metadata.json`。",
        "",
    ])
    Path(output_path).write_text("\n".join(lines), encoding="utf-8")


def compare(runs_dir, output_dir):
    runs = load_runs(runs_dir)
    run_rows = summarize_runs(runs)
    aggregated = aggregate_runs(run_rows)
    output_dir = Path(output_dir)
    write_csv(output_dir / "run_summary.csv", list(run_rows[0].keys()), run_rows)
    write_csv(output_dir / "aggregated_summary.csv", list(aggregated[0].keys()), aggregated)
    create_plots(runs, aggregated, output_dir)
    create_report(runs, run_rows, aggregated, output_dir / "experiment_report.md")
    return aggregated


def main():
    parser = argparse.ArgumentParser(description="汇总 MiniGrid 实验结果并生成图表")
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    compare(args.runs, args.output)


if __name__ == "__main__":
    main()
