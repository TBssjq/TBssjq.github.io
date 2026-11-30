# 02 从 C++ 到 Python

## 容器与内存管理

C++ 的 `std::vector<int>` 对应 Python 的 `list`。`std::array` 或连续数组对应 NumPy 数组。图像张量使用 PyTorch 的 `torch.Tensor`，它可以保存在 CPU 或 CUDA 设备上。

```cpp
std::vector<int> labels = {0, 1, 2};
for (int label : labels) {
    std::cout << label << std::endl;
}
```

```python
labels = [0, 1, 2]
for label in labels:
    print(label)
```

Python 使用引用计数与垃圾回收管理对象生命周期。`torch.Tensor` 通常由 PyTorch 管理内存，调用 `.to(device)` 后可以访问目标设备上的张量。计算图中不再需要的中间结果可以由 PyTorch 自动释放。

## 类、成员函数与继承

C++ 类通过构造函数初始化成员，通过成员函数定义行为。PyTorch 网络继承 `nn.Module`，在 `__init__` 中注册卷积层、归一化层和全连接层，在 `forward` 中定义输入到输出的计算。

```cpp
class LinearLayer {
public:
    torch::Tensor forward(const torch::Tensor& input) {
        return torch::linear(input, weight, bias);
    }
};
```

```python
class LinearLayer(nn.Module):
    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(128, 10)

    def forward(self, inputs):
        return self.linear(inputs)
```

`nn.Module.__call__` 会调用 `forward`，同时执行模块钩子等内部逻辑。项目通过 `model(images)` 执行前向计算。C++ 中直接调用 `forward()` 的做法在 Python 中应改为调用模块对象。

## 头文件、链接与模块导入

C++ 使用头文件声明接口，使用链接器合并目标文件。Python 使用模块组织代码。`from .model import SmallCNN` 从当前包导入类，作用与声明接口、链接实现相对应。

```python
from cnn_lab.config import load_experiment_config
from cnn_lab.data import create_data_loaders
from cnn_lab.model import SmallCNN
```

`__main__.py` 对应可执行入口。`python -m cnn_lab train` 会先导入 `cnn_lab` 包，再解析 `train` 子命令并调用训练函数。

## 类型声明与动态类型

Python 变量无需在声明时指定类型，函数可以使用类型注解说明输入和输出。类型注解有助于阅读代码，运行时仍由实际对象决定行为。

```python
def add(left: int, right: int) -> int:
    return left + right
```

项目的 `ExperimentConfig` 使用 `@dataclass(frozen=True)` 集中保存配置。`frozen=True` 使实例创建后不能修改字段，实验过程可以保持配置稳定。

## 引用、拷贝与原地操作

C++ 中需要区分对象、引用和拷贝。Python 中对象默认按引用传递，`tensor.to(device)` 在设备不一致时返回新张量，`ReLU(inplace=True)` 会原地修改输入张量。

项目训练时显式赋值：

```python
images = images.to(device)
targets = targets.to(device)
```

这样可以保证后续损失计算使用目标设备上的数据。自动求导图通常要求避免对需要梯度的叶子张量执行原地修改。

## 自动求导与反向传播

C++ 手写反向传播时，需要为每个操作保存输入、输出和梯度公式。PyTorch 在前向计算时记录操作图，调用 `backward()` 后自动计算梯度。

```python
optimizer.zero_grad(set_to_none=True)
logits = model(images)
loss = criterion(logits, targets)
loss.backward()
optimizer.step()
```

四行代码分别对应清空旧梯度、前向计算、反向传播、更新参数。`optimizer.zero_grad()` 对应每一轮开始前清空梯度累加器。`optimizer.step()` 根据梯度更新参数。

## 梯度生命周期与推理模式

训练需要保留计算图，因此默认开启梯度记录。验证和预测只需要输出结果，可以使用 `torch.inference_mode()` 关闭梯度记录并减少内存占用。

```python
with torch.inference_mode():
    logits = model(images)
    predictions = logits.argmax(dim=1)
```

这种上下文管理器类似 C++ 中限定一段代码所需资源的 RAII 作用域。离开上下文后，临时状态自动恢复。

## 训练模式与推理模式

`Dropout` 和 `BatchNorm` 在训练与推理时行为不同。训练时执行：

```python
model.train()
```

验证和预测时执行：

```python
model.eval()
```

`model.eval()` 让 Dropout 保持全部激活，并让 BatchNorm 使用训练阶段累计的均值和方差统计。加载模型后，`load_checkpoint()` 自动调用 `eval()`。

## 张量形状与索引

CIFAR-10 单张图像转换为张量后的形状为 `(3, 32, 32)`，依次为通道、高度、宽度。一个批次增加批次维度，形状为 `(N, 3, 32, 32)`。

```python
batch_size, channels, height, width = images.shape
```

`torch.flatten(features, 1)` 保留批次维度，将其余维度展开。`logits.argmax(dim=1)` 对每个样本选择得分最高的类别索引。

## 训练循环的 C++ 对应关系

| C++ 概念 | Python 与 PyTorch 对应内容 |
| --- | --- |
| 范围循环 | `for images, targets in loader` |
| 函数对象 | `nn.Module` 与 `criterion` |
| 参数累加器 | `Parameter` 张量 |
| 手动梯度计算 | `loss.backward()` |
| 参数更新函数 | `optimizer.step()` |
| 文件序列化 | `torch.save()` 与 `torch.load()` |
| 智能指针 | Python 引用与 PyTorch 对象管理 |
| 独立线程任务 | `DataLoader(num_workers=...)` |
