# 01 项目结构与运行入口

## 目录职责

- `configs/default.json`：环境、算法、奖励、种子和实验规模。
- `minigrid_lab/envs.py`：环境包装、观察转换、并行训练环境。
- `minigrid_lab/rewards.py`：三种奖励方案与势函数。
- `minigrid_lab/networks.py`：图像与方向特征提取器。
- `minigrid_lab/models.py`：PPO/DQN 创建与加载。
- `minigrid_lab/callbacks.py`：回合日志、周期评估和最佳模型。
- `minigrid_lab/evaluate.py`：固定种子评估、行为统计和视频回放。
- `minigrid_lab/train.py`：单项训练与完整实验矩阵。
- `minigrid_lab/compare.py`：CSV 汇总、图表和 Markdown 报告。
- `minigrid_lab/io_utils.py`：CSV 与 JSON 输出。
- `tests/`：奖励、网络和评估测试。

`train.py` 负责组织一次实验，其他模块分别处理环境、奖励、网络、模型、日志和评估。每个实验写入独立目录，目录名称由算法、地图、奖励和种子组成。

## 配置内容

`configs/default.json` 包含四类参数：

- 环境：地图编号、短名称、最大步数。
- 模型：PPO 与 DQN 的学习率、批量大小、折扣因子等。
- 奖励：步数惩罚、势函数系数。
- 实验：训练种子、评估回合数、验证种子偏移、测试种子偏移、训练规模。

完整配置决定实验是否公平。修改奖励方案时，需要保留算法、地图、种子、训练步数和网络结构。

## 单项训练

```bash
python -m minigrid_lab.train --profile smoke --algorithm PPO --env empty --reward potential --seed 0
```

该命令依次完成：

1. 读取配置并固定随机种子。
2. 创建训练环境与并行环境。
3. 创建 PPO 模型。
4. 执行训练并记录回合日志。
5. 周期性使用固定地图评估。
6. 保存最终模型和最佳模型。
7. 从磁盘加载最佳模型。
8. 执行 20 回合最终评估并保存回放。
9. 写入运行元数据。

## 完整实验

```bash
python -m minigrid_lab.train --profile full --suite
```

实验矩阵按照算法、地图、奖励、种子逐层展开。当前配置生成 36 组实验。每次运行使用独立输出目录，已有目录会触发错误，避免覆盖原始结果。

## 结果汇总

```bash
python -m minigrid_lab.compare --runs ../../runs/minigrid --output ../../runs/minigrid-summary
```

汇总程序读取每次运行的 `run_metadata.json` 与 `evaluation.csv`，生成单次结果、多种子统计、成功率图、原始回报图、学习曲线和 Markdown 报告。

## 运行元数据

`run_metadata.json` 记录：

- 实际训练步数、并行环境数量、评估频率。
- 模型超参数、奖励参数、特征维度。
- 20 个验证种子与 20 个测试种子。
- 最终成功率和成功回合平均指标。
- 依赖版本、运行耗时、最佳周期评分。

这些信息用于复现实验，也便于答辩时说明实验条件。
