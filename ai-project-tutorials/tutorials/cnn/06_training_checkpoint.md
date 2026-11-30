# 06 训练、保存与加载

## 训练命令

在 `projects/cnn` 目录运行 Smoke：

```bash
python -m cnn_lab train --profile smoke --output .artifacts/smoke --device cpu
```

运行 Full 基线：

```bash
python -m cnn_lab train \
  --profile full \
  --run-name baseline \
  --no-augment \
  --no-dropout \
  --output .artifacts/comparison \
  --device auto
```

`--device auto` 在 CUDA 可用时使用 CUDA，否则使用 CPU。显式指定 `--device cuda` 时，如果 CUDA 不可用，程序立即报错。

首次运行会下载真实 CIFAR-10 数据。数据已经存在时，可以使用 `--no-download` 禁止网络访问：

```bash
python -m cnn_lab train \
  --profile smoke \
  --output .artifacts/smoke-offline \
  --data-root .data \
  --no-download \
  --device cpu
```

## 配置合并

`load_experiment_config()` 先读取 `configs/default.json`，再根据 profile 选择参数，最后应用命令行覆盖值。例如：

```bash
python -m cnn_lab train \
  --profile smoke \
  --epochs 2 \
  --batch-size 64 \
  --learning-rate 0.0005 \
  --seed 7 \
  --augment \
  --dropout 0.3 \
  --output .artifacts/custom
```

`--dropout` 后省略数值时使用 0.3。`--no-dropout` 设置为 0.0。`--augment` 与 `--no-augment` 明确控制增强，避免依赖隐式默认值。

## 超参数表

| 超参数 | Smoke | Full | 作用 |
| --- | --- | --- | --- |
| epoch 数量 | 1 | 20 | 遍历训练集的次数 |
| batch size | 128 | 128 | 每次参数更新使用的样本数 |
| learning rate | 0.001 | 0.001 | AdamW 更新步长 |
| weight decay | 0.0001 | 0.0001 | 参数正则化强度 |
| seed | 42 | 42 | 固定随机过程 |
| num workers | 0 | 0 | 数据加载进程数量 |
| augment | false | false | 随机裁剪与水平翻转总开关 |
| dropout | 0.0 | 0.0 | 全连接层激活丢弃概率 |
| validation fraction | 0.1 | 0.1 | 官方训练集中的验证比例 |

对照实验保持 Full 行中的所有公共参数一致，只改变 augment 和 dropout。

## 训练循环

`run_epoch()` 接收模型、数据加载器、设备、损失函数与可选优化器。传入优化器时执行训练，未传入时执行验证。

```python
training = optimizer is not None
model.train(training)
with torch.set_grad_enabled(training):
    for images, targets in loader:
        images = images.to(device)
        targets = targets.to(device)
        if training:
            optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, targets)
        if training:
            loss.backward()
            optimizer.step()
```

训练阶段保留梯度图并更新参数。验证阶段关闭梯度记录，不执行反向传播和参数更新。每个批次的损失乘以实际批次大小后累加，最后除以总样本数。

每个 epoch 生成一条历史记录：

```text
epoch
train_loss
train_accuracy
validation_loss
validation_accuracy
learning_rate
epoch_seconds
```

历史立即写入 `history.csv`，训练结束后绘制 `training_curves.png`。准确率保存为 0 到 1 的小数，例如 0.75 表示 75%。

## 最佳模型选择

训练开始前，最佳验证准确率设为 -1，最佳验证损失设为无穷大。每个 epoch 的验证结束后执行判断：

1. 验证准确率更高时保存模型。
2. 验证准确率相同时，验证损失更低者保存模型。
3. 其他情况保留已有最佳模型。

保存文件名为 `best_model.pt`。每个 epoch 的验证结果都会保留在 `history.csv` 中，可以检查最佳 epoch 出现的位置与后续拟合趋势。

## 训练输出

```bash
python -m cnn_lab train --profile smoke --output .artifacts/run1
```

运行目录名由以下信息组成：

```text
smoke_seed42_aug0_dropout000
```

如果增加 `--run-name baseline`，目录名为：

```text
baseline_smoke_seed42_aug0_dropout000
```

程序拒绝写入已经存在的实验目录。需要重新运行时，使用新的 `--output` 根目录或新的 `--run-name`。

## 测试集评估

训练结束会自动加载最佳模型并评估测试集。独立评估命令如下：

```bash
python -m cnn_lab evaluate \
  --checkpoint .artifacts/comparison/baseline_full_seed42_aug0_dropout000/best_model.pt \
  --profile full \
  --output-dir .artifacts/baseline-evaluation \
  --data-root .data \
  --device cpu
```

评估器从检查点读取归一化参数、类别名称和输入尺寸，再构建官方测试集加载器。Full profile 默认使用全部 10000 张测试图像。Smoke 模型默认使用 1000 张测试图像。

只评估部分测试图像时显式传入 `--test-limit`：

```bash
python -m cnn_lab evaluate \
  --checkpoint .artifacts/smoke/smoke_seed42_aug0_dropout000/best_model.pt \
  --profile smoke \
  --test-limit 200 \
  --output-dir .artifacts/smoke-200-evaluation
```

课程报告的测试准确率应使用 Full 配置和全部测试样本。

## 模型加载与预测

```bash
python -m cnn_lab predict \
  --checkpoint .artifacts/comparison/baseline_full_seed42_aug0_dropout000/best_model.pt \
  --image path/to/your_image.jpg \
  --output-dir .artifacts/prediction-baseline \
  --device cpu \
  --top-k 5
```

输出文件 `prediction.json` 的主要字段如下：

| 字段 | 含义 |
| --- | --- |
| `predicted_class` | 最高概率类别名称 |
| `class_index` | 最高概率类别索引 |
| `confidence` | 最高概率值 |
| `top_k` | 概率最高的若干类别、索引和概率 |
| `input_size` | 模型输入形状 |
| `image_path` | 输入图片绝对路径 |
| `model_path` | 模型文件绝对路径 |
| `device` | 实际运行设备 |

置信度是模型输出概率，不等同于预测正确率。对于训练分布之外的图片，模型仍会给出十个类别中的概率分布，概率可能偏高。

## 网页后端调用

后端可以把模型路径、图片路径、设备与输出目录作为请求参数。以下示例使用当前 Python 解释器启动子进程：

```python
import json
import subprocess
import sys
from pathlib import Path

project_dir = Path("D:/project/TBssjq.github.io-main/ai-project-tutorials/projects/cnn")
request_output_dir = Path("D:/service/output/cnn") / "request-001"
checkpoint_path = project_dir / ".artifacts/comparison/baseline_full_seed42_aug0_dropout000/best_model.pt"
image_path = Path("D:/service/uploads/request-001.jpg")

command = [
    sys.executable,
    "-m",
    "cnn_lab",
    "predict",
    "--checkpoint",
    str(checkpoint_path),
    "--image",
    str(image_path),
    "--output-dir",
    str(request_output_dir),
    "--device",
    "cpu",
]
subprocess.run(command, cwd=project_dir, check=True, capture_output=True, text=True)
result = json.loads((request_output_dir / "prediction.json").read_text(encoding="utf-8"))
```

子进程退出后读取 JSON。后端应限制图片大小和格式，使用独立请求目录，并在服务层校验路径。训练任务同样可以通过 `--output` 指定服务端实验根目录。

## 官方教程对应内容

[PyTorch 官方 CIFAR-10 分类教程](https://pytorch.org/tutorials/beginner/blitz/cifar10_tutorial.html) 使用 `CrossEntropyLoss`、SGD、`zero_grad()`、`forward()`、`backward()`、`step()` 完成训练，并使用 `state_dict` 保存和加载模型。本项目保留这一核心流程，增加验证集、最佳模型选择、明确预处理元数据和完整评估产物。
