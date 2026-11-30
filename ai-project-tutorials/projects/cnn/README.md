# CIFAR-10 CNN 实验命令速查

详细教程位于 [tutorials/cnn](../../tutorials/cnn/README.md)。

## 运行位置

```bash
cd D:/project/TBssjq.github.io-main/ai-project-tutorials/projects/cnn
```

运行前需要已有 Python、PyTorch、torchvision、NumPy、Matplotlib 与 Pillow。本文不包含环境安装步骤。

## 单元测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖模型前后向形状、参数梯度、模型保存加载、增强开关、图像归一化、分层划分、指标计算与图片输出。测试无需下载 CIFAR-10。

## Smoke 训练与评估

```bash
python -m cnn_lab train --profile smoke --output .artifacts/smoke --device cpu

python -m cnn_lab evaluate \
  --checkpoint .artifacts/smoke/smoke_seed42_aug0_dropout000/best_model.pt \
  --profile smoke \
  --output-dir .artifacts/smoke-evaluation \
  --device cpu
```

首次训练会通过 torchvision 下载真实 CIFAR-10 数据到 `.data/`。Smoke 使用 1024 个训练样本、512 个验证样本、1000 个测试样本和 1 个 epoch。Smoke 用于验证完整流程，准确率不能作为课程报告结果。

## 单张图片预测

```bash
python -m cnn_lab predict \
  --checkpoint .artifacts/smoke/smoke_seed42_aug0_dropout000/best_model.pt \
  --image path/to/your_image.jpg \
  --output-dir .artifacts/prediction \
  --device cpu \
  --top-k 5
```

预测结果写入 `prediction.json`，包含预测类别、类别索引、置信度与前五个候选类别。图片会转换为 RGB，并缩放到模型输入的 32×32。

## 完整对照实验

以下四次训练保持 `full` profile、随机种子、数据划分、模型结构、优化器和训练轮数一致，只改变数据增强与 Dropout。

```bash
python -m cnn_lab train --profile full --run-name baseline --no-augment --no-dropout --output .artifacts/comparison

python -m cnn_lab train --profile full --run-name augment --augment --no-dropout --output .artifacts/comparison

python -m cnn_lab train --profile full --run-name dropout --no-augment --dropout 0.3 --output .artifacts/comparison

python -m cnn_lab train --profile full --run-name augment_dropout --augment --dropout 0.3 --output .artifacts/comparison
```

每次运行生成独立目录，已有目录会立即报错，避免覆盖实验产物。

## 常用参数

| 参数 | 作用 |
| --- | --- |
| `--profile smoke/full` | 选择配置中的实验规模 |
| `--output` | 训练输出根目录 |
| `--output-dir` | 评估或预测输出目录 |
| `--data-root` | CIFAR-10 数据目录 |
| `--augment` / `--no-augment` | 开启或关闭随机裁剪与水平翻转 |
| `--dropout 0.3` / `--no-dropout` | 设置或关闭 Dropout |
| `--epochs` | 覆盖训练轮数 |
| `--batch-size` | 覆盖批次大小 |
| `--learning-rate` | 覆盖学习率 |
| `--seed` | 覆盖随机种子 |
| `--num-workers` | 设置数据加载进程数量 |
| `--device auto/cpu/cuda` | 选择运行设备 |
| `--no-download` | 禁止下载，要求数据已经存在 |

## 训练产物

每次训练目录包含：

- `best_model.pt`：按验证准确率选择的最佳模型，验证准确率相同时选择验证损失更低的模型。
- `history.csv`：每个 epoch 的训练损失、训练准确率、验证损失、验证准确率、学习率与耗时。
- `training_curves.png`：训练与验证曲线。
- `evaluation.json`：最佳模型在测试集上的损失、准确率、宏平均与加权平均指标、混淆矩阵。
- `per_class_metrics.csv`：每个类别的 support、precision、recall、F1 与准确率。
- `predictions.csv`：逐样本真实类别、预测类别与置信度。
- `confusion_matrix.png`：测试集混淆矩阵，每格显示数量与行百分比。
- `run_metadata.json`：配置、划分数量、最佳 epoch、软件版本、测试指标与运行目录。

## 后端调用

后端可以使用 `subprocess.run` 调用上述命令，并通过 `--output`、`--output-dir`、`--data-root` 指定服务端路径。命令退出后再读取 JSON。网页后端接入示例见 [第 08 章](../../tutorials/cnn/08_evaluation_report.md)。
