# 04 数据管道

## CIFAR-10 数据

`torchvision.datasets.CIFAR10` 提供真实 CIFAR-10 数据。首次运行设置 `download=True` 时，torchvision 从官方来源下载训练与测试数据。下载失败会直接报错，项目不会生成替代数据。

| 类别索引 | 英文名称 | 中文含义 |
| --- | --- | --- |
| 0 | airplane | 飞机 |
| 1 | automobile | 汽车 |
| 2 | bird | 鸟 |
| 3 | cat | 猫 |
| 4 | deer | 鹿 |
| 5 | dog | 狗 |
| 6 | frog | 青蛙 |
| 7 | horse | 马 |
| 8 | ship | 船 |
| 9 | truck | 卡车 |

## 训练与验证划分

官方训练集包含 50000 张图像。`stratified_validation_indices()` 按类别分别打乱索引，为每个类别取 10% 作为验证集，因此得到 5000 张验证图像和 45000 张训练图像。

分层划分保证每个类别在训练集与验证集中保持相同比例。划分使用独立随机种子 42。训练与验证数据来自同一份官方训练集，但样本索引没有交集。

官方测试集包含 10000 张图像，全部保留用于最终评估。`run_metadata.json` 记录三个集合的数量、划分种子和 `training_and_validation_overlap: 0`。

Smoke 在完整划分结果上分别取训练集前 1024 个样本、验证集前 512 个样本、官方测试集前 1000 个样本。这些限制只用于快速验证代码链路。

## 训练预处理

开启增强时，`make_transforms(augment=True)` 依次执行：

1. `RandomCrop((32, 32), padding=4, padding_mode="reflect")`：先反射填充，再随机裁剪 32×32 区域。
2. `RandomHorizontalFlip(p=0.5)`：以 0.5 概率水平翻转。
3. `ToImage()`：把 PIL 图像转换为图像张量，保持原始数值范围。
4. `ToDtype(torch.float32, scale=True)`：转换为 float32，并把 `[0, 255]` 缩放到 `[0, 1]`。
5. `Normalize(mean, std)`：按通道归一化。

关闭增强时保留后三个步骤。训练、验证和测试使用同一组归一化参数：

```text
mean = (0.4914, 0.4822, 0.4465)
std  = (0.2470, 0.2435, 0.2616)
```

归一化公式为：

```text
归一化数值 = (原始数值 / 255 - mean) / std
```

归一化使各通道数值尺度接近，有利于优化。验证集和测试集只执行确定性预处理，保证评估结果可重复。

## 验证与测试预处理

验证和测试调用 `make_transforms(False, ...)`，数据管道只包含确定性转换。Dropout 在模型中执行，模型加载后处于 `eval()` 模式，BatchNorm 使用累计统计，Dropout 不丢弃激活。

## 单张图片预处理

预测新图片时，`predict.py` 依次执行：

1. 使用 Pillow 打开图片并转换为 RGB。
2. 使用 `Resize((32, 32), antialias=True)` 调整尺寸。
3. 转换为 float32 并缩放到 `[0, 1]`。
4. 使用检查点中保存的 mean 和 std 归一化。
5. 增加批次维度，得到 `(1, 3, 32, 32)`。

归一化参数来自模型检查点，调用方不需要重复输入。这样模型保存后仍能恢复正确的预测预处理。

## DataLoader

`DataLoader` 负责批次化、打乱和数据加载。训练加载器设置 `shuffle=True`，验证和测试加载器设置 `shuffle=False`。训练加载器使用由随机种子创建的 `torch.Generator`，保证相同配置下批次顺序可重复。

项目默认 `num_workers=0`，在主进程中加载数据，适合 Windows 调试与课程环境。需要提高数据加载速度时可以通过 `--num-workers` 设置进程数量。启用多进程后，应同时固定 worker 随机种子，并记录系统与参数配置。

## 随机种子

`seed_everything()` 设置 Python、NumPy、PyTorch 与 CUDA 随机种子，并关闭 cuDNN 自动算法选择。分层验证集使用独立生成器，训练批次顺序使用另一个由相同种子初始化的生成器。

随机种子固定后，相同设备、软件版本和参数应得到一致结果。CPU 与 CUDA 的浮点计算可能产生微小差异。数据增强和 Dropout 会消耗随机数，因此增强实验的批次内容与基线实验不同，这是实验处理本身的一部分。

## 数据增强的适用范围

随机裁剪鼓励模型关注物体局部结构，水平翻转利用 CIFAR-10 中常见目标的左右对称性。垂直翻转可能改变飞机、汽车等类别的正常朝向，项目不启用垂直翻转。测试时也不执行随机增强。

增强只改变训练图像，不改变真实标签。项目不执行需要成对混合图像的 MixUp 或 CutMix，保持损失函数和标签处理简单。

## 数据检查要点

运行训练后，应在 `run_metadata.json` 中核对：

- Full 配置的数量为训练 45000、验证 5000、测试 10000。
- Smoke 配置的数量为训练 1024、验证 512、测试 1000。
- 训练集与验证集没有重叠。
- 测试来源为 CIFAR-10 官方测试集。
- mean、std 与模型检查点中的归一化参数一致。

完整参考内容见 [torchvision transforms 文档](https://docs.pytorch.org/vision/stable/transforms.html)。该文档说明张量图像形状为 `(C, H, W)`，float 图像通常位于 `[0, 1]`，`ToDtype(scale=True)` 可同时转换类型和范围，`Normalize` 按通道执行归一化。
