# 08 评估、报告与 PPT

## 指标口径

### 准确率

准确率为预测正确的样本数除以总样本数：

```text
accuracy = 预测正确的样本数 / 全部样本数
```

多分类任务中，每个样本只属于一个真实类别。项目通过混淆矩阵对角线求和得到正确数，再除以样本总数。总体准确率等于每个真实类别召回率按 support 加权平均。

### Precision

某个类别的 precision 表示预测为该类别的样本中，真实类别正确的比例：

```text
precision(class) = TP(class) / 预测为该类别的全部样本数
```

预测数量为零时，项目将该类别的 precision 记为 0。

### Recall

某个类别的 recall 表示真实属于该类别的样本中，被正确识别的比例：

```text
recall(class) = TP(class) / 真实属于该类别的全部样本数
```

在 CIFAR-10 中，每个类别的 recall 就是该类别的分类准确率。真实类别样本数为零时，项目将该类别的 recall 记为 0。

### F1

F1 为 precision 与 recall 的调和平均：

```text
F1(class) = 2 × precision(class) × recall(class) / (precision(class) + recall(class))
```

precision 与 recall 同时为零时，F1 记为 0。

### 宏平均与加权平均

宏平均对十个类别等权计算。加权平均按每个类别的 support 加权。类别数量不平衡时，两类平均的数值会不同。CIFAR-10 测试集各类别各 1000 张图像，宏平均与加权平均更接近；Smoke 的固定前缀不保证类别均衡。

项目 JSON 输出：

- `accuracy`
- `macro_precision`、`macro_recall`、`macro_f1`
- `weighted_precision`、`weighted_recall`、`weighted_f1`
- `per_class`
- `confusion_matrix`
- `sample_count`、`correct_count`、`loss`

`per_class_metrics.csv` 中每行对应一个类别。`support` 是真实类别样本数，`predicted_count` 是预测类别样本数，`true_positive` 是混淆矩阵对角线数量。

## 混淆矩阵

混淆矩阵的行表示真实类别，列表示预测类别。对角线为正确预测。`confusion_matrix.png` 每格上方为样本数量，下方为占该真实类别总数的百分比。

报告应选择完整矩阵，并圈出或说明主要混淆类别。类别名称使用英文，与 JSON 和 CSV 保持一致。

## 课程报告结构

### 任务与数据

说明 CIFAR-10 的十个类别、图像尺寸、官方训练集与测试集数量、45000/5000 训练验证划分和 Smoke 限制。

### 模型结构

说明三个卷积块、卷积核大小、BatchNorm、ReLU、最大池化、2048 维展平向量、128 维隐藏层、Dropout 和十类输出。可以引用第 03 章的维度表。

### 训练设置

列出 profile、epoch、batch size、学习率、weight decay、优化器、种子、设备与软件版本。明确说明 Smoke 只用于流程检查。

### 对照实验

展示四次实验的配置、最佳 epoch、验证准确率、测试准确率、宏平均 F1 和加权 F1。引用四次 `training_curves.png`，比较训练与验证曲线。

### 类别表现

展示代表性实验的 `per_class_metrics.csv` 和混淆矩阵。分析弱小类别与主要混淆方向。至少比较基线与最终选择配置的类别表现。

### 拟合分析

根据训练损失、验证损失、训练准确率和验证准确率判断过拟合或欠拟合。解释增强和 Dropout 对曲线的影响。结论需要引用实际曲线。

### 预测演示

展示一张真实输入图片和 `prediction.json`。说明图片预处理、预测类别、置信度和类别分布。图片应符合 CIFAR-10 的物体范围。

### 局限与改进

说明单一种子、小型 CNN、测试集多次比较、置信度校准和分布外图片的局限。改进方向可以包括增加随机种子、调整模型容量、尝试其他增强、使用学习率调度或改进错误分析。

## 后端接口接入

后端通过命令行调用模型，不把训练过程放进网页请求。训练任务可以提前完成，预测服务加载 `best_model.pt`。

```python
import json
import subprocess
import sys
from pathlib import Path

project_dir = Path("D:/project/TBssjq.github.io-main/ai-project-tutorials/projects/cnn")
request_output_dir = Path("D:/service/output/cnn") / "request-002"
checkpoint_path = project_dir / ".artifacts/comparison/augment_dropout_full_seed42_aug1_dropout030/best_model.pt"
image_path = Path("D:/service/uploads/request-002.jpg")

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
    "--top-k",
    "5",
]
subprocess.run(command, cwd=project_dir, check=True, capture_output=True, text=True)
prediction = json.loads((request_output_dir / "prediction.json").read_text(encoding="utf-8"))
```

服务层需要完成图片格式检查、文件大小限制、请求目录创建、路径校验和并发控制。每个请求使用独立输出目录，避免覆盖其他请求结果。命令失败时 `check=True` 抛出异常，服务层可以记录进程输出并返回错误状态。

## 常见错误

| 错误或现象 | 检查位置 | 处理方法 |
| --- | --- | --- |
| `ModuleNotFoundError: cnn_lab` | 当前目录与 Python 路径 | 在 `projects/cnn` 目录运行命令 |
| CIFAR-10 下载失败 | 网络与 `.data/` | 确认可以访问官方下载地址；已有数据时使用 `--no-download` |
| CUDA 不可用 | 设备选择 | 使用 `--device cpu`，或确认 CUDA 环境 |
| 输出目录已存在 | `--output` 与 `--run-name` | 使用新的输出目录或实验名称 |
| 输入形状错误 | 图像转换 | 保持 `(N, 3, 32, 32)`，不要传入 `(N, 32, 32, 3)` |
| 训练与预测结果差异大 | 预处理 | 使用检查点中的 mean、std 和 input size |
| Dropout 未生效 | 模型模式 | 训练调用 `model.train()`，验证预测调用 `model.eval()` |
| 验证内存占用过高 | 梯度记录 | 验证预测使用 `torch.inference_mode()` |
| 损失为 NaN | 学习率与输入 | 降低学习率，检查归一化和标签 |
| 模型只记住训练样本 | 训练验证差距 | 增加数据、开启增强、使用 Dropout、减少模型容量 |
| 训练充分但准确率很低 | 数据与参数更新 | 检查标签映射、损失函数、优化器与梯度 |
| 测试准确率突然升高 | 评估样本数 | 检查 `--test-limit` 与 `run_metadata.json` |
| 新图片预测不合理 | 图片分布 | 使用接近 CIFAR-10 的物体图片，检查图片方向与裁剪 |
| 多进程数据加载报错 | Windows 入口 | 使用 `python -m cnn_lab`，确认主入口保护 |

## Git 提交清单

以下命令由学习者在课程提交时执行。提交内容限于 `projects/cnn` 和 `tutorials/cnn`：

```bash
git status
git diff --check
git add ai-project-tutorials/projects/cnn/cnn_lab
git add ai-project-tutorials/projects/cnn/configs/default.json
git add ai-project-tutorials/projects/cnn/tests
git add ai-project-tutorials/projects/cnn/README.md
git add ai-project-tutorials/projects/cnn/.gitignore
git add ai-project-tutorials/tutorials/cnn
git commit -m "feat: add CIFAR-10 CNN tutorial and experiments"
```

提交前逐项确认：

- 源代码、配置、测试和教程完整。
- `.data/`、`.artifacts/`、模型文件和缓存没有进入提交。
- 所有 Python 文件可以导入。
- `python -m unittest discover -s tests -v` 全部通过。
- Smoke 完整训练、评估和预测已经实际运行。
- Full 四次实验产物保存在本地，并在报告中记录路径。
- 报告数值来自真实 JSON 和 CSV。
- 教程没有环境安装步骤。
- 提交信息说明新增 CNN 项目与教程。

## PPT 页面安排

建议制作 12 页。

1. 标题：CIFAR-10 图像分类与 CNN 实验。
2. 任务与数据：十类图像、图像尺寸、数据规模。
3. 数据划分：45000 训练、5000 验证、10000 测试。
4. CNN 原理：卷积、ReLU、池化、全连接。
5. 模型结构：三个卷积块与维度变化图。
6. 训练流程：前向、损失、反向、参数更新、最佳模型。
7. 四组对照实验：增强与 Dropout 配置表。
8. 训练曲线：基线与增强配置的损失和准确率。
9. 总体指标：四次实验的验证与测试准确率、F1。
10. 类别表现：混淆矩阵与每类指标。
11. 单张预测：输入图片、预测 JSON、置信度。
12. 结论、局限与改进：过拟合判断、实际效果、后续方向。

页面 8 到 10 必须使用本项目实际输出。图表保留坐标轴、类别名称和图例。预测页说明置信度不等于正确率。

## AI 辅助边界与本人完成部分

AI 可以用于解释官方文档、说明 C++ 与 Python 概念对应关系、检查代码结构、辅助编写测试、整理报告段落和提出排错方向。AI 生成内容需要学习者逐行阅读并验证。

学习者本人需要完成：

- 实际运行单元测试、Smoke 与 Full 训练。
- 核对数据下载来源、划分数量和输出文件。
- 阅读训练曲线与混淆矩阵，形成自己的分析。
- 从真实 JSON 和 CSV 提取报告数值。
- 选择并解释最终配置。
- 演示单张图片预测。
- 制作 PPT 并检查每页数据。
- 说明 AI 辅助范围与本人验证过程。

不得使用 mock、假数据或推测数值替代真实运行结果。AI 可以帮助表达已经完成的实验，不能替代实验执行和结果判断。
