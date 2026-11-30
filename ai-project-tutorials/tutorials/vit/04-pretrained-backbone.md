# 04 预训练模型与冻结骨干

## 权重选择

项目使用 `ViT_B_16_Weights.IMAGENET1K_V1`。根据 [torchvision ViT-B/16 官方文档](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.vit_b_16.html)，该权重使用 DeIT 训练配方从零训练，ImageNet-1K top-1 准确率为 81.072%，包含 86,567,656 个参数，最小输入尺寸为 224×224，文件大小约 330.3 MB。

ImageNet 准确率用于说明预训练骨干的来源，不能作为 CIFAR-10 五分类任务的测试成绩。项目最终报告的数字来自 `runs/` 中的真实训练与评估文件。

## 创建模型

`model.py` 使用 torchvision 的真实多权重 API：

```python
from torchvision.models import ViT_B_16_Weights, vit_b_16

weights = ViT_B_16_Weights.IMAGENET1K_V1
model = vit_b_16(weights=weights, image_size=224)
```

首次调用会从 PyTorch 官方地址下载权重。torchvision 将权重保存到缓存目录，可以通过 `TORCH_HOME` 指定缓存根目录。下载失败时程序会显示网络错误，不会切换到随机权重继续训练。

## 替换分类头

CIFAR-10 五类任务需要五个输出。项目先读取 ViT 的隐藏维度，再替换原始 1000 类分类头：

```python
from torch import nn

hidden_dim = model.hidden_dim
model.heads = nn.Sequential(nn.Linear(hidden_dim, len(classes)))
```

新的分类头参数量为 `768 × 5 + 5 = 3845`。分类头在训练开始时随机初始化，随机种子为 2025。

## 冻结骨干

冻结操作将全部参数的 `requires_grad` 设置为 `False`，随后只打开新分类头：

```python
for parameter in model.parameters():
    parameter.requires_grad = False
for parameter in model.heads.parameters():
    parameter.requires_grad = True
```

优化器只接收分类头参数：

```python
optimizer = torch.optim.AdamW(
    [parameter for parameter in model.heads.parameters() if parameter.requires_grad],
    lr=0.001,
    weight_decay=0.0,
)
```

这样可以检查冻结是否生效：

```python
print(sum(parameter.numel() for parameter in model.heads.parameters()))
# 3845
print(any(parameter.requires_grad for parameter in model.encoder.parameters()))
# False
```

骨干冻结后，训练计算仍然需要执行完整 ViT 前向，但不需要保存骨干中间层的梯度图。训练内存与单次前向开销仍然存在。

## 训练模式与评估模式

ViT Encoder 包含 Dropout。冻结骨干时，其特征提取行为应保持稳定。项目在每个训练 epoch 开始执行以下设置：

```python
def prepare_training(model):
    model.train()
    model.conv_proj.eval()
    model.encoder.eval()
```

分类头保持训练模式，Patch 投影和 Encoder 保持评估模式。验证和测试执行 `model.eval()`。数据集中的随机水平翻转仍会在训练图片输入模型前发生。

## 预处理

`ViT_B_16_Weights.IMAGENET1K_V1.transforms()` 的官方流程包括缩放到 256、中心裁剪到 224、转换到 `[0, 1]` 和 ImageNet 标准化。项目按照该流程处理 CIFAR-10 图片：

```python
transforms.Compose([
    transforms.Resize(256, interpolation=InterpolationMode.BILINEAR, antialias=True),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])
```

单元测试使用同一张随机 RGB 图片比较项目预处理与官方 `weights.transforms()`，要求两个输出完全一致。

训练集额外使用 `RandomHorizontalFlip(p=0.5)`。验证集和测试集保持确定性预处理。所有遮挡都在标准化之后执行，填充值 0 对应 ImageNet 通道均值。

## 本地权重与离线运行

训练模型需要真实权重。离线环境可以提前将 `vit_b_16-c867db91.pth` 放入 torchvision 的检查点缓存目录。使用 `TORCH_HOME` 时，缓存位置为 `<TORCH_HOME>/hub/checkpoints`。

CIFAR-10 使用 `--data-dir` 指定本地根目录：

```bash
python -m vit_lab train --profile smoke --data-dir /path/to/cifar10 --output-dir runs/smoke
```

该目录需要包含 `cifar-10-batches-py`。程序不会将随机初始化的 ViT 当作预训练模型记录。

## 保存与加载策略

项目保存完整 `state_dict`、类别配置、输入尺寸、Patch 大小、最佳 epoch 和验证 macro F1。加载时先用 `weights=None` 创建同结构模型，再载入本地参数：

```python
model, _ = create_model(
    num_classes=len(config["classes"]),
    image_size=config["image_size"],
    patch_size=config["patch_size"],
    pretrained=False,
)
model.load_state_dict(checkpoint["state_dict"])
```

因此独立评估和本地图片预测不需要再次下载预训练权重。`torch.load(..., weights_only=True)` 限制检查点反序列化内容，项目保存的配置、字符串、数值和张量均在该模式支持范围内。

## 检查项

- `run_summary.json` 的权重名称为 `ViT_B_16_Weights.IMAGENET1K_V1`。
- `total_parameters` 包含替换后的五分类头。
- `trainable_parameters` 为 3845。
- `frozen_backbone` 为 `true`。
- 分类头之外的参数没有梯度。
- 检查点加载后输出与保存前一致。
