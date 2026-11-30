# 02 C++ 到 Python 的工程迁移

## 关注点的变化

C++ 程序通常显式管理对象生命周期、头文件、编译单元和链接过程。Python 项目通过包、模块、虚拟环境和依赖声明组织代码。本项目的 Python 包 `vit_lab` 使用相对导入连接内部模块，入口为 `python -m vit_lab`。

| C++ 概念 | Python 对应事物 | 本项目位置 |
| --- | --- | --- |
| 头文件声明与源文件实现 | 模块、函数、类型注解 | `vit_lab/*.py` |
| 编译与链接 | Python 导入与运行时绑定 | `__main__.py` |
| RAII 与析构函数 | 上下文管理器、对象回收 | `with Image.open(...)` |
| `std::vector<T>` | `list[T]`、`torch.Tensor` | 标签、预测、图像批次 |
| `std::filesystem::path` | `pathlib.Path` | 配置、检查点、输出目录 |
| 模板容器与算法 | 列表推导、生成器、库函数 | 标签映射、指标计算 |
| 独立测试框架 | `unittest` | `tests/` |

## 张量维度优先

图像分类代码需要持续确认张量形状。PyTorch 图像批次使用 `(B, C, H, W)`，Transformer Token 序列使用 `(B, N, D)`。

```python
import torch

images = torch.randn(8, 3, 224, 224)
patches = images.unfold(2, 16, 16).unfold(3, 16, 16)
# patches: (8, 3, 14, 16, 14, 16)
patches = patches.permute(0, 2, 4, 1, 3, 5).reshape(8, 196, 3 * 16 * 16)
# patches: (8, 196, 768)
```

`unfold` 解释形状变化，真实模型使用 `Conv2d(kernel_size=16, stride=16)` 完成 Patch 投影。卷积输出为 `(8, 768, 14, 14)`，展平空间维度并转置后得到 `(8, 196, 768)`。

## 对象所有权与显存

Python 的变量引用会延长张量生命周期。训练循环中，每个 batch 的图像、标签、logits、概率和中间结果都会占用内存。项目在 CPU 或 CUDA 上执行模型前向，使用 `loss.item()` 将标量转移到 Python 数值，使用 `.detach().cpu().tolist()` 收集指标。这样不会把整张计算图长期保存在历史记录中。

```python
images = images.to(device)
targets = targets.to(device)
logits = model(images)
loss = criterion(logits, targets)
optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
# 仅保留用于绘制曲线的 Python 数值。
batch_loss = loss.item()
```

本项目冻结骨干，因此分类头需要梯度，骨干前向不需要建立梯度图。训练与验证分别使用 `torch.set_grad_enabled(training)`，评估使用 `torch.inference_mode()`。

## 模块边界

配置模块不读取数据集，数据模块不创建模型，指标模块不依赖训练流程。这样的边界使单元测试可以在不下载权重的情况下验证遮挡、张量形状和指标计算。

```text
config.py → data.py → model.py → train.py → evaluate.py
                 ↘ occlusion.py      ↘ metrics.py
```

`train.py` 在最后调用 `evaluate.py`，表示完整训练命令会生成训练与测试报告。`evaluate.py` 也可以单独运行，用于复现已有检查点的测试结果。

## 错误处理方式

项目采用 fast-fail。类别数量超出 3 到 5、输入尺寸无法整除 Patch 大小、遮挡比例超出范围、检查点格式不匹配时，函数在出错位置抛出异常。数据下载失败、权重下载失败、CUDA 不可用也会直接显示真实错误。

```python
if self.image_size % self.patch_size != 0:
    raise ValueError("image_size 必须能够被 patch_size 整除")
```

## 可复现运行

将命令、profile、数据目录和输出目录记录在实验笔记中。随机种子需要覆盖四个来源：模型初始化、样本选择、DataLoader 顺序、遮挡位置。项目将训练遮挡增强种子与测试遮挡种子分开，避免增强实验改变测试遮挡图片。

```bash
python -m vit_lab train --profile smoke --device cpu --output-dir runs/smoke
python -m unittest discover -s tests -v
```

相同软件版本、相同硬件和相同种子下，CPU 结果可以复现。CUDA 的某些算子可能使用非确定实现；项目调用 `torch.use_deterministic_algorithms(True)`，遇到不支持确定性的算子时会直接报错。

## 迁移检查清单

- 每个数组操作之后核对维度顺序。
- 标签从 CIFAR-10 的 0 到 9 映射到五类的 0 到 4。
- 原始 CIFAR-10 索引写入逐样本 CSV。
- 模型、优化器与损失函数使用相同的设备。
- 保存检查点后实际重新加载并推理。
- 测试图片不参与训练和最佳 epoch 选择。
