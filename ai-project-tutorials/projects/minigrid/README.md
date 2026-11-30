# MiniGrid 迷宫导航与开门取钥匙

本项目使用 Stable-Baselines3 训练 PPO，完成 `MiniGrid-Empty-5x5-v0` 与 `MiniGrid-DoorKey-5x5-v0`。代码同时提供 DQN 对照入口、三种训练奖励、固定地图评估、训练日志、逐回合 CSV、成功与失败回放、汇总图表和实验报告。

详细学习过程见 [MiniGrid 教程](../../tutorials/minigrid/README.md)。

## 文件职责

- `configs/default.json`：环境、算法、奖励、种子和实验规模。
- `minigrid_lab/envs.py`：环境包装、观察转换、并行训练环境。
- `minigrid_lab/rewards.py`：原始奖励、步数惩罚、距离势函数塑形。
- `minigrid_lab/networks.py`：卷积特征提取器与方向特征。
- `minigrid_lab/models.py`：PPO/DQN 创建与加载。
- `minigrid_lab/callbacks.py`：训练回合日志、周期评估、最佳模型。
- `minigrid_lab/evaluate.py`：固定种子评估、行为统计、成功与失败视频。
- `minigrid_lab/train.py`：单项训练与完整实验矩阵。
- `minigrid_lab/compare.py`：CSV 汇总、图表和 Markdown 报告。
- `minigrid_lab/io_utils.py`：CSV 与 JSON 输出。
- `tests/`：奖励、网络、评估可复现性测试。

## 三个项目阶段

1. 先运行 `MiniGrid-Empty-5x5-v0`，理解观察、动作、稀疏奖励、成功与截断。
2. 再运行 `MiniGrid-DoorKey-5x5-v0`，分析拿钥匙、开门和到达目标的完整行为链。
3. 使用相同训练预算、网络结构、地图种子和评估回合比较奖励方案。

## 快速运行

以下命令不包含环境安装步骤。

### 短实验

```bash
cd projects/minigrid
python -m minigrid_lab.train --profile smoke --algorithm PPO --env empty --reward potential --seed 0
```

```bash
python -m minigrid_lab.train --profile smoke --algorithm PPO --env doorkey --reward step_penalty --seed 0
```

每次训练会创建一个独立目录，重复目录会直接报错，避免覆盖已有实验。

### 完整实验矩阵

```bash
python -m minigrid_lab.train --profile full --suite
```

完整矩阵包含 2 种算法、2 张地图、3 种奖励、3 个训练种子，共 36 组实验。每组使用相同训练步数和相同网络结构。

### 汇总实验

```bash
python -m minigrid_lab.compare --runs ../../runs/minigrid --output ../../runs/minigrid-summary
```

## 观察与动作

环境原始观察包含 `image`、`direction` 和 `mission`。`mission` 是文本任务描述，本项目只将图像与方向输入网络。

- 图像形状：`(7, 7, 3)`，数值范围 `[0, 255]`。
- 包装后的图像形状：`(3, 7, 7)`，适配 PyTorch 卷积。
- 方向：`0` 到 `3`，分别表示向右、向下、向左、向上。
- 动作：`left`、`right`、`forward`、`pickup`、`drop`、`toggle`、`done`。

网络使用三层卷积提取局部地图特征，再拼接方向特征，经过全连接层输出 128 维特征。PPO 和 DQN 都使用 `MultiInputPolicy` 与该特征提取器。

## 奖励方案

设环境返回的原始奖励为 `r`，智能体距离目标格子的曼哈顿距离为 `d`，势函数为 `Φ(s) = -d(s)`。

```text
sparse:       R = r
step_penalty: R = r - 0.01
potential:    R = r + 0.2 × (0.99 × Φ(s_next) - Φ(s))
```

`step_cost` 与 `potential_scale` 可以在 `configs/default.json` 中修改。

训练日志中的 `reward` 是塑形后的奖励，`raw_return` 是原始 MiniGrid 回报。最终评估固定使用原始奖励，避免不同奖励方案的数字尺度影响比较。

## 公平比较口径

- 训练种子：`0`、`1`、`2`。
- 验证种子：`10000` 到 `10019`，用于周期评估与最佳模型选择。
- 测试种子：`20000` 到 `20019`，只用于训练结束后的最终评估。
- 所有模型在每个测试种子下运行一个完整回合，不挑选回合。
- 同一算法、地图、奖励方案使用相同训练步数、网络结构、超参数和并行环境数量。
- 改变奖励方案时，只修改奖励函数及系数。
- 最终决策指标为成功率、成功回合平均原始回报、成功回合平均步数。
- 失败回合的原始回报与步数记为不适用。
- 完整实验报告中的标准差来自不同训练种子。

训练地图、验证地图和测试地图通过不同种子集合预先划分。周期评估只使用验证地图，最终评估只使用测试地图。

## 输出文件

每次运行目录包含：

- `final_model.zip`：训练结束时的模型。
- `best_model.zip`：周期评估选出的模型。
- `train_episodes.csv`：训练回合日志。
- `evaluations.csv`：周期评估结果。
- `evaluation.csv`：最终逐回合评估结果。
- `run_metadata.json`：配置、版本和最终指标。
- `replays/failure_episode_*.mp4`：失败回合视频。
- `replays/success_episode_*.mp4`：成功回合视频。
- `replays/failures.csv`：失败回合索引。
- `replays/replays.csv`：全部回放文件索引。

`best_model.zip` 根据固定评估回合的成功率、成功回合原始回报和成功回合平均步数选择。最终评估会重新从磁盘加载该模型，验证保存与加载流程。

## 模型加载

```python
from minigrid_lab.models import load_model

model = load_model("PPO", "runs/minigrid/ppo_empty_potential_seed0/best_model.zip")
```

DQN 模型将 `"PPO"` 改为 `"DQN"`。

## 失败分析

`evaluation.csv` 记录每个回合的：

- 成功、终止、截断状态。
- 步数、原始回报、七种动作次数。
- 唯一位置数、携带钥匙步数、开门步数。
- 位置轨迹 JSON、回放文件名。

DoorKey 失败行为分为没有持续携带钥匙、没有打开门、开门后未到达目标。先查看失败视频，再修改一个因素，例如调整 `potential_scale`、增加训练步数或修改方向特征，然后使用相同评估种子复测。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖三种奖励公式、未知奖励报错、原始回报重置、特征提取器输出与梯度、固定种子评估可复现性、20 回合 CSV 输出。

## 提交材料

完整考核需要保留源码、模型、原始训练日志、评测 CSV、README、成功与失败回放、实验报告和答辩 PPT。PPT 应包含任务定义、奖励方案、实验设置、主要结果、失败分析、代码引用，以及 AI 辅助范围和本人完成部分。
