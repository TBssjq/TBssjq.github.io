# 05 模型代码逐段解释

## ConvBlock 卷积块

`model.py` 中的 `ConvBlock` 将两次卷积、BatchNorm、ReLU 和一次最大池化组合为一个可复用模块。

```python
class ConvBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),
        )
```

第一个 `Conv2d` 把输入通道数转换为输出通道数。第二个 `Conv2d` 在输出通道数上继续提取特征。两次卷积都使用 3×3 卷积核和填充 1，因此保持高度、宽度。

`BatchNorm2d` 的通道数与卷积输出一致。`ReLU(inplace=True)` 原地应用 ReLU，减少临时张量。`MaxPool2d` 把高度和宽度减半。

`forward()` 只调用注册的层序列：

```python
def forward(self, inputs: torch.Tensor) -> torch.Tensor:
    return self.layers(inputs)
```

## SmallCNN 网络结构

`SmallCNN` 包含三个卷积块和一个分类器：

```python
self.features = nn.Sequential(
    ConvBlock(3, 32),
    ConvBlock(32, 64),
    ConvBlock(64, 128),
)
```

三个卷积块的通道变化为 3→32、32→64、64→128。每次池化后空间尺寸减半，最终特征图形状为 `(N, 128, 4, 4)`。

分类器代码如下：

```python
self.classifier = nn.Sequential(
    nn.Flatten(),
    nn.Linear(128 * 4 * 4, 128),
    nn.ReLU(inplace=True),
    nn.Dropout(p=dropout),
    nn.Linear(128, num_classes),
)
```

`nn.Flatten()` 默认从第 1 维开始展平，保留批次维。`128 * 4 * 4` 等于 2048。第一个 `Linear` 将特征映射到 128 维，ReLU 引入非线性，Dropout 执行正则化，第二个 `Linear` 输出十个类别得分。

`dropout=0.0` 时 Dropout 层保留在模型中，前向计算不改变输入。这样基线与正则化实验使用相同模块结构，只改变丢弃概率。

## 前向计算

```python
def forward(self, inputs: torch.Tensor) -> torch.Tensor:
    features = self.features(inputs)
    return self.classifier(features)
```

输入形状为 `(N, 3, 32, 32)`，输出形状为 `(N, 10)`。输出为 logits，直接传入 `CrossEntropyLoss`。单张预测时再使用 `torch.softmax()` 转换为概率。

## Dropout 的工作方式

训练阶段，Dropout 按概率随机把部分激活置为零，并对保留值进行缩放，以维持期望尺度。推理阶段，Dropout 使用全部激活，不执行随机丢弃。

Dropout 减少网络对少量神经元的依赖，有助于缓解过拟合。概率过大可能造成欠拟合。对照实验使用 0.3，并在基线下保持 0.0。

## 参数数量与模型规模

`run_metadata.json` 中的 `parameter_count` 由模型参数实际计算：

```python
sum(parameter.numel() for parameter in model.parameters())
```

单元测试要求参数总量小于一百万。项目使用三次空间下采样和 128 维隐藏层，控制计算量与过拟合风险。

## 检查点内容

`save_checkpoint()` 保存以下内容：

- `format_version`：检查点格式版本。
- `model_state`：卷积、BatchNorm 与全连接层的参数和缓冲区。
- `model_config`：类别数与 Dropout 概率。
- `class_names`：类别索引到名称的映射。
- `normalization`：训练使用的 mean 与 std。
- `input_size`：输入通道、高度与宽度。
- `training_config`：完整实验配置。
- `epoch`：最佳模型对应的 epoch。
- `metrics`：最佳模型对应的训练与验证指标。
- `torch_version`：保存时的 PyTorch 版本字符串。

保存时先写入同目录临时文件，再通过 `replace()` 原子替换目标文件，避免中断时留下半个检查点。

## 加载检查点

`load_checkpoint()` 使用 `weights_only=True` 读取可信的本项目检查点。该模式只允许张量和基础数据类型，降低加载不可信文件的风险。检查点不保存自定义 Python 类实例，因此保存的版本字段使用普通字符串。

```python
checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
model = SmallCNN(
    num_classes=model_config["num_classes"],
    dropout=model_config["dropout"],
).to(device)
model.load_state_dict(checkpoint["model_state"])
model.eval()
```

加载过程根据检查点重建相同结构，恢复权重和 BatchNorm 统计，并切换到推理模式。`map_location` 允许把 CUDA 上保存的模型加载到 CPU。

## 保存模型与保存完整训练状态

本项目最佳模型检查点面向预测和测试，保存模型权重、预处理和指标，不保存优化器状态。若需要从训练中断处继续，应额外保存优化器状态、随机数状态、当前 epoch 和训练历史。当前项目侧重完整的独立训练与预测流程。

## 单元测试覆盖

`tests/test_model.py` 检查：

- 批次大小为 1 和 4 时输出形状均为 `(batch_size, 10)`。
- 输出全部为有限数值。
- 反向传播后第一个卷积层存在有限梯度。
- 参数总量小于一百万。
- 保存并重新加载后，同一输入得到完全一致的输出。
- 加载后的模型处于推理模式。
- 非法 Dropout 概率立即报错。
