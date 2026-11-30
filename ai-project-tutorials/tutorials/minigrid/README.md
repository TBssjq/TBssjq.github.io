# MiniGrid 强化学习教程

本教程从 `MiniGrid-Empty-5x5-v0` 开始，完成 `MiniGrid-DoorKey-5x5-v0` 的迷宫导航与开门取钥匙任务。读者需要具备扎实 C++ 基础，教程不包含 Python、PyTorch、Gymnasium 或 Bun 的环境安装与配置。

## 学习路径

1. [项目结构与运行入口](01-project-structure.md)
2. [从 C++ 过渡到 Python 实现](02-cpp-to-python.md)
3. [观察、动作、奖励与结束条件](03-environment.md)
4. [PPO 与网络结构](04-ppo-network.md)
5. [三种奖励方案与奖励塑形](05-rewards.md)
6. [训练、保存、加载与日志](06-training.md)
7. [公平实验设计](07-experiment-design.md)
8. [评估、失败分析与针对性改进](08-evaluation.md)
9. [报告、答辩 PPT 与 Git 提交](09-report.md)

## 项目代码

[MiniGrid 项目代码](../../projects/minigrid/README.md) 包含完整参考实现。所有训练与评估都使用真实 MiniGrid 环境和真实 Stable-Baselines3 模型。

## 常用命令

以下命令在 `ai-project-tutorials` 目录执行。

```bash
cd projects/minigrid
python -m unittest discover -s tests -v
python -m minigrid_lab.train --profile smoke --algorithm PPO --env empty --reward sparse --seed 0
python -m minigrid_lab.train --profile smoke --algorithm PPO --env doorkey --reward potential --seed 0
python -m minigrid_lab.train --profile full --suite
python -m minigrid_lab.compare --runs ../../runs/minigrid --output ../../runs/minigrid-summary
```

## 网页调试

```bash
cd apps/web
bun run start
```

打开 `http://127.0.0.1:4173/minigrid`，可以提交单项训练或完整实验矩阵，查看实时日志、逐回合 CSV、模型文件、图表和成功与失败回放。

## 完成标准

完成本项目后，应能够解释每个观察字段、每个动作、奖励塑形公式、PPO 更新过程、网络张量形状、固定地图评估方法和失败行为。提交材料需要包含源码、模型、原始日志、评测 CSV、README、成功与失败回放、报告和答辩 PPT。
