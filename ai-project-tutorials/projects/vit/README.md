# ViT 图像分类与遮挡分析

项目使用 `torchvision.models.vit_b_16` 的真实 `ViT_B_16_Weights.IMAGENET1K_V1` 权重，在 CIFAR-10 的 airplane、automobile、bird、cat、deer 五类上训练新的线性分类头。Patch 投影、Transformer Encoder、class token 和位置编码全部冻结。

## 运行位置

以下命令在 `ai-project-tutorials/projects/vit` 目录执行。

```bash
cd ai-project-tutorials/projects/vit
```

环境需要已经安装 PyTorch、torchvision、Pillow 和 matplotlib。首次运行会下载 CIFAR-10 与约 330.3 MB 的 ViT 权重；下载完成后使用本地缓存。离线环境应提前准备数据与权重缓存，再通过 `--data-dir` 指定 CIFAR-10 根目录。

## 单元测试

单元测试创建真实 ViT 架构，使用 `weights=None`，不会下载权重。

```bash
python -m unittest discover -s tests -v
```

## Smoke 流程

```bash
python -m vit_lab train --profile smoke --device cpu --output-dir runs/smoke
```

smoke 配置包含每类 24 张训练图片、8 张验证图片、10 张测试图片，执行 2 个 epoch。

## Full 流程

```bash
python -m vit_lab train --profile full --device cuda --output-dir runs/full
```

没有 CUDA 时将 `--device cuda` 改成 `--device cpu`。full 配置包含每类 400 张训练图片、100 张验证图片、200 张测试图片，执行 8 个 epoch。

## 遮挡增强对照

两次训练使用相同的数据划分、模型初始化种子、训练轮数和学习率，唯一差异为 `--occlusion-augment`。

```bash
python -m vit_lab train --profile full --data-dir data --output-dir runs/full_clear
python -m vit_lab train --profile full --data-dir data --occlusion-augment --output-dir runs/full_augment
```

遮挡增强以 0.5 的概率作用于训练批次，命中时随机选择约 10% 或约 30% Patch。验证过程始终使用清晰图片。

## 独立评估

训练命令会自动重新加载 `best_model.pt`，再评估同一组测试图片的三种条件。

```bash
python -m vit_lab evaluate \
  --checkpoint runs/full/best_model.pt \
  --profile full \
  --data-dir data \
  --output-dir runs/full/evaluation \
  --device cuda
```

评估输出：

- `training_history.csv`：每个 epoch 的 loss、accuracy、macro F1 和耗时。
- `run_summary.json`：配置、权重地址、参数量、最佳 epoch 和训练记录。
- `best_model.pt`：完整模型参数、配置与最佳验证 macro F1。
- `evaluation/occlusion_accuracy.csv`：清晰图、10% 遮挡、30% 遮挡的汇总准确率与 macro F1。
- `evaluation/per_class_metrics.csv`：三种条件的逐类 precision、recall、F1 和 support。
- `evaluation/sample_predictions.csv`：每个样本在每种条件下的真实类别、预测类别、置信度和遮挡 Patch 数量。
- `evaluation/confusion_*.png`：三种条件的混淆矩阵。
- `evaluation/typical_cases.png` 与 `typical_cases.csv`：固定规则选择的典型案例拼图。
- `evaluation/evaluation.json`：包含逐类指标的完整评估报告。

## 本地图片预测

```bash
python -m vit_lab predict \
  --checkpoint runs/full/best_model.pt \
  --device cuda \
  --output runs/predictions.json \
  --csv runs/predictions.csv \
  data/local_cat.jpg data/local_bird.jpg
```

图片会转换为 RGB，使用双线性插值缩放到 256×256，再中心裁剪到 224×224，最后应用 ImageNet 均值和标准差。该流程与 `IMAGENET1K_V1.transforms()` 一致。输出概率通过 softmax 归一化。

## 固定随机种子

| 用途 | 种子 |
| --- | --- |
| Python、PyTorch、CUDA 初始化与数据加载 | 2025 |
| 训练与验证样本选择 | 1107 |
| 测试样本选择 | 12107 |
| 三种测试遮挡条件 | 3407 |
| 训练遮挡增强 | 2718 |

测试图片在三种条件下保持相同顺序。224×224 输入与 16×16 Patch 形成 14×14 网格，共 196 个 Patch；10% 遮挡固定为 20 个 Patch，30% 遮挡固定为 59 个 Patch。
