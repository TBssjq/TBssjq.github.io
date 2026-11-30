# 09 报告、答辩 PPT 与 Git 提交

## 实验报告结构

报告应包含以下内容：

1. 任务定义：Empty 与 DoorKey 的目标、动作和结束条件。
2. 环境接口：观察字段、图像形状、方向取值、七种动作。
3. 模型结构：卷积特征提取器、方向特征、策略头和价值头。
4. 奖励方案：三种公式、系数和选择依据。
5. 实验设置：训练步数、网络结构、地图种子、评估种子、随机种子。
6. 主要结果：成功率、成功回合原始回报、成功回合平均步数。
7. 学习曲线：周期评估成功率与最终结果。
8. 失败分析：至少一个失败回放和一次针对性改进。
9. 复现信息：依赖版本、命令、输出文件。
10. AI 辅助说明：AI 完成的工作和本人完成的工作。

## 答辩 PPT 页面

建议制作 10 到 12 页：

- 项目目标与任务流程。
- MiniGrid 观察和动作。
- PPO 与网络结构。
- 三种奖励方案。
- 公平实验设置。
- Empty 主要结果。
- DoorKey 主要结果。
- 训练曲线与种子差异。
- 成功回放。
- 失败回放与改进。
- 代码与输出文件引用。
- AI 辅助范围与个人完成部分。

图表应标注地图、算法、奖励方案和种子数量。不要只展示最高成功率，应同时展示标准差和失败案例。

## 代码引用

答辩引用代码时使用文件路径和行号，例如：

```text
projects/minigrid/minigrid_lab/rewards.py
projects/minigrid/minigrid_lab/networks.py
projects/minigrid/minigrid_lab/evaluate.py
```

讲解奖励塑形时引用势函数差分，讲解网络时引用卷积和方向特征，讲解评估时引用固定种子与成功回合指标。

## 提交文件

建议提交目录包含：

- `projects/minigrid/`：完整源码与测试。
- `tutorials/minigrid/`：详细教程。
- `runs/minigrid/`：全部真实实验产物。
- `minigrid-report.md`：实验报告。
- `minigrid-defense.pptx`：答辩 PPT。

`runs/minigrid/` 中每次训练保留独立目录，并包含 `train_episodes.csv`、`evaluations.csv`、`evaluation.csv`、`run_metadata.json`、`best_model.zip` 和 `replays/`。

每次训练都应保留独立目录。模型文件、训练日志和评测 CSV 来自同一次运行，不能混合不同实验的结果。

## Git 提交前检查

- `.admin-token`、`.env`、私钥和凭据没有进入提交。
- `runs/`、数据集、模型缓存和 `__pycache__/` 已按照项目规则排除。
- 原始训练日志没有删除失败回合。
- 成功与失败回放可以正常打开。
- README 中的命令与当前 CLI 参数一致。
- 单元测试、短实验和结果汇总全部通过。

## AI 辅助范围说明

可以使用以下表述：

- AI 协助搭建项目结构、编写参考代码、整理教程和生成测试。
- AI 协助解释 MiniGrid、Gymnasium、Stable-Baselines3 的接口。
- 本人负责运行真实实验、检查日志、观看回放、分析失败、调整参数和制作答辩材料。
- 所有提交结果来自本人实际运行，AI 没有伪造训练数据或评估结果。

说明应具体到实际工作，避免只写“使用了 AI”。
