# 06 训练、保存、加载与日志

## 创建训练环境

```python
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
```

短实验使用两个并行环境，完整实验使用四个。并行环境在同一时间步分别交互，Stable-Baselines3 将它们的观察组成批量输入。

## 创建模型

```python
model = create_model(algorithm, train_env, model_parameters, features_dim, seed)
```

PPO 与 DQN 使用相同观察空间、相同策略类型和相同特征提取器。算法差异来自各自的更新方法。这样比较算法时，网络结构保持一致。

## 回合日志

`EpisodeEvaluationCallback` 在每个环境回合结束时读取 `Monitor` 的 `episode` 信息，并写入 `train_episodes.csv`：

- `timestep`：当前训练步数。
- `episode`：本次运行中的回合编号。
- `reward`：塑形后的回合奖励。
- `raw_return`：原始回合回报。
- `length`：回合步数。
- `success`：是否成功。

回调使用独立计数器生成回合编号，避免不同并行环境的回合时间重叠造成混淆。

## 周期评估

达到 `eval_freq` 后，回调在训练环境之外创建独立评估环境，使用固定 20 个种子评估当前模型。结果写入 `evaluations.csv`。

最佳模型按照以下顺序选择：

1. 成功率更高。
2. 成功率相同时，成功回合平均原始回报更高。
3. 前两项相同时，成功回合平均步数更短。

周期评估用于保存训练过程中的最佳模型。最终评估会从磁盘重新加载该模型，确认模型文件可以独立使用。

## 保存与加载

```python
model.save(run_dir / "final_model.zip")
best_model = load_model(algorithm, callback.best_model_path)
```

自定义特征提取器需要随模型一起保存。加载时通过 `custom_objects` 注册 `MiniGridFeaturesExtractor`。

## 输出目录

每次运行目录包含：

- `final_model.zip`：训练结束时的参数。
- `best_model.zip`：周期评估选出的参数。
- `train_episodes.csv`：训练回合日志。
- `evaluations.csv`：周期评估结果。
- `evaluation.csv`：最终逐回合评估结果。
- `run_metadata.json`：配置、版本和最终指标。
- `replays/`：成功与失败视频及回放索引。

`final_model.zip` 是训练结束时的参数，`best_model.zip` 是周期评估选出的参数。提交时建议同时保留，并在报告中说明最终结果使用哪一个。

## 训练预算

Empty 完整训练为 200000 步，DoorKey 完整训练为 500000 步。增加 DoorKey 预算的原因是智能体需要学习寻找钥匙、携带钥匙、开门和到达目标的连续行为。

短实验使用 256 步和 512 步，只用于验证流程，不能作为完整考核的性能结论。

## 可复现性

同一种子下，环境生成、网络初始化、动作采样和数据加载顺序需要固定。项目设置 Python、NumPy 和 PyTorch 随机种子。不同硬件或库版本仍可能产生微小数值差异，因此需要记录 `run_metadata.json` 中的依赖版本。
