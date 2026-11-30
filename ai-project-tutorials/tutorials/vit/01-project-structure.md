# 01 项目拆解与实验设计

## 实验目标

项目回答两个问题：

1. ImageNet-1K 预训练 ViT 能否通过训练一个很小的分类头，完成 CIFAR-10 五类图像分类。
2. 图像局部信息被 Patch 级遮挡后，分类结果如何变化；训练时加入同类遮挡能否改善遮挡图片的表现。

实验选择 airplane、automobile、bird、cat、deer。五类具有可辨认的轮廓和局部结构，同时保留飞机与鸟、汽车与鹿等容易发生语义混淆的类别。

## 代码目录

- `configs/default.json`：类别、数据规模、训练参数和随机种子。
- `tests/test_metrics.py`：分类指标测试。
- `tests/test_model.py`：真实 ViT 架构、冻结参数和检查点测试。
- `tests/test_occlusion.py`：Patch 遮挡测试。
- `vit_lab/config.py`：配置读取、参数检查和随机种子。
- `vit_lab/data.py`：CIFAR-10 读取、固定子集、标签重映射和 DataLoader。
- `vit_lab/model.py`：预训练模型、分类头、冻结参数和检查点。
- `vit_lab/occlusion.py`：Patch 网格遮挡。
- `vit_lab/train.py`：训练、最佳模型选择和自动评估。
- `vit_lab/evaluate.py`：三种条件、逐样本记录、混淆矩阵和典型案例拼图。
- `vit_lab/predict.py`：本地图片推理。
- `vit_lab/metrics.py`：分类指标。
- `vit_lab/__main__.py`：命令行入口。
- `runs/`：训练与评估输出。

`config.py` 负责读取 profile、检查参数和设置随机种子。`data.py` 负责真实 CIFAR-10 读取、固定类别子集、标签重映射和 DataLoader。`model.py` 负责预训练模型、分类头、冻结参数和检查点。`occlusion.py` 负责 Patch 网格遮挡。`train.py` 负责训练、最佳模型选择和自动评估。`evaluate.py` 负责三种条件、逐样本记录、混淆矩阵和典型案例拼图。`predict.py` 负责本地图片推理。`metrics.py` 独立实现分类指标，便于单元测试核对计算结果。

## 数据流

```mermaid
flowchart LR
    A[CIFAR-10 真实图片] --> B[固定五类子集]
    B --> C[缩放与标准化]
    C --> D[ViT Patch 投影]
    D --> E[冻结 Transformer Encoder]
    E --> F[可训练 Linear 分类头]
    F --> G[五类概率]
    C --> H[Patch 遮挡]
    H --> D
    G --> I[逐样本 CSV 与汇总指标]
```

训练阶段使用训练集拟合分类头，使用验证集 macro F1 选择最佳 epoch。测试集只在训练全部结束后使用。`train.py` 保存最佳模型后会调用 `evaluate.py` 从磁盘重新加载，确保保存与加载流程得到实际验证。

## Profile 与超参数

| 参数 | smoke | full | 说明 |
| --- | --- | --- | --- |
| 每类训练图片 | 24 | 400 | 五类合计 120 或 2000 张 |
| 每类验证图片 | 8 | 100 | 五类合计 40 或 500 张 |
| 每类测试图片 | 10 | 200 | 五类合计 50 或 1000 张 |
| epoch | 2 | 8 | 每个 epoch 遍历完整训练子集 |
| batch size | 8 | 32 | 可通过命令行覆盖 |
| 学习率 | 0.0003 | 0.001 | AdamW 仅优化分类头 |
| weight decay | 0.0 | 0.0 | 当前分类头较小 |
| 输入尺寸 | 224×224 | 224×224 | 官方权重最小输入尺寸 |
| Patch 大小 | 16×16 | 16×16 | 与 Patch 投影权重匹配 |
| Patch 网格 | 14×14 | 14×14 | 196 个图像 Patch |
| 类别数 | 5 | 5 | CIFAR-10 原始标签映射到 0 到 4 |
| 遮挡增强概率 | 0.5 | 0.5 | 仅开启 `--occlusion-augment` 时生效 |

smoke 用于检查数据读取、训练、保存、加载、评估与绘图是否全部运行。full 用于形成正式实验数据。两份结果需要分别标注 profile，避免将 smoke 数字作为正式结论。

## 输出文件

| 文件 | 内容 | 使用方式 |
| --- | --- | --- |
| `training_history.csv` | epoch、loss、accuracy、macro F1、学习率、耗时 | 绘制训练曲线，检查收敛 |
| `run_summary.json` | 配置、权重、参数量、最佳 epoch | 复现实验与核对设置 |
| `best_model.pt` | 完整参数、配置、最佳 epoch、验证 macro F1 | 独立评估与预测 |
| `occlusion_accuracy.csv` | 三种条件汇总指标 | 制作准确率柱状图 |
| `per_class_metrics.csv` | 三种条件逐类指标 | 分析类别差异 |
| `sample_predictions.csv` | 每个样本在每种条件下的预测 | 计算配对变化与错误案例 |
| `confusion_*.png` | 混淆矩阵 | 观察类别混淆 |
| `typical_cases.png` | 同一图片的三种条件 | 报告与 PPT 典型案例 |

## 实验公平性

清晰图对照模型和遮挡增强模型使用相同 profile、类别、数据划分、初始化种子、batch size、学习率和训练轮数。两次训练命令只改变 `--occlusion-augment`。遮挡评估对两个模型使用完全相同的测试图片、样本顺序、Patch 网格、遮挡数量和遮挡种子。

## 验收检查

运行结束后依次检查：

- `run_summary.json` 中 `frozen_backbone` 为 `true`，权重名称为 `ViT_B_16_Weights.IMAGENET1K_V1`。
- 可训练参数量为 `768 × 5 + 5 = 3845`。
- `evaluation.json` 中 `loaded_from_disk` 为 `true`。
- 三种条件的 `support` 相同，均为测试样本总数。
- 10% 与 30% 条件每张图片分别遮挡 20 与 59 个 Patch。
- 逐样本 CSV 中同一 `sample_id` 在三种条件下各出现一次。
