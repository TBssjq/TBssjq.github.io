# 05 CIFAR-10 数据与 Patch 遮挡实现

## 读取真实 CIFAR-10

项目使用 `torchvision.datasets.CIFAR10` 读取真实训练集与测试集。训练集包含 50,000 张 32×32 图片，测试集包含 10,000 张 32×32 图片。程序只选择五类，并将原始标签映射为连续索引：

| CIFAR-10 类别 | 原始索引 | 新索引 |
| --- | --- | --- |
| airplane | 0 | 0 |
| automobile | 1 | 1 |
| bird | 2 | 2 |
| cat | 3 | 3 |
| deer | 4 | 4 |

## 固定样本选择

`fixed_indices` 对每个类别单独创建随机数生成器。种子为 `split_seed + 新类别索引`，因此增加或调整其他类别不会改变已选类别的抽样序列。训练与验证从训练集抽取，测试从测试集抽取。

| 子集 | 基础种子 |
| --- | --- |
| 训练 | 1107 |
| 验证 | 11107 |
| 测试 | 12107 |

训练和验证抽样独立进行，程序检查两个索引集合的交集，出现重复样本时直接抛出异常。测试样本在三种遮挡条件下保持相同顺序。DataLoader 使用种子 2026 的 `torch.Generator`，测试加载不启用 shuffle。

## 保留原始索引

每个 batch 返回三部分：

```python
images, labels, original_indices = next(iter(loader))
# images: (B, 3, 224, 224)
# labels: (B,)
# original_indices: (B,)
```

`sample_predictions.csv` 写入 `sample_id`，即 CIFAR-10 原始索引。报告可以据此回到真实数据，核对预测和遮挡位置。

## Patch 遮挡数量

遮挡比例转换为 Patch 数量时使用四舍五入：

```python
def occluded_patch_count(num_patches, ratio):
    if not 0.0 <= ratio <= 1.0:
        raise ValueError("遮挡比例必须位于 [0, 1]")
    return int(round(num_patches * ratio))
```

224×224 输入形成 196 个 Patch：

- `round(196 × 0.10) = 20`。
- `round(196 × 0.30) = 59`。

报告应同时写出比例与实际 Patch 数量，30% 对应的实际像素比例为 `59 / 196 ≈ 30.10%`。

## 遮挡实现

`apply_occlusion` 接收形状为 `(B, C, H, W)` 的标准化图像。它验证高宽能够被 Patch 大小整除，为每张图片生成独立的随机排列，选择前若干个 Patch 索引，再将这些 Patch 的所有像素设置为填充值。

```python
def apply_occlusion(images, patch_size, ratio, seed, fill_value=0.0):
    batch_size, _, height, width = images.shape
    grid_height = height // patch_size
    grid_width = width // patch_size
    count = occluded_patch_count(grid_height * grid_width, ratio)
    generator = torch.Generator(device="cpu")
    output = images.clone()
    pixel_mask = torch.zeros((batch_size, 1, height, width), dtype=torch.bool)
    for index in range(batch_size):
        generator.manual_seed(seed + index)
        chosen = torch.randperm(grid_height * grid_width, generator=generator)[:count]
        for patch_index in chosen.tolist():
            row = patch_index // grid_width
            column = patch_index % grid_width
            top = row * patch_size
            left = column * patch_size
            output[index, :, top:top + patch_size, left:left + patch_size] = fill_value
            pixel_mask[index, :, top:top + patch_size, left:left + patch_size] = True
    return output, pixel_mask
```

填充值 0 位于标准化空间，反标准化后对应 ImageNet 均值，显示为灰色。遮挡保持图像尺寸、通道数和 Tensor 类型不变。三种条件都不删除 Token，也不改变 class token。

## 测试遮挡种子

`evaluate.py` 为三种条件设置独立基础种子：

| 条件 | 基础种子 |
| --- | --- |
| clear | 3407 |
| occlusion_10 | 1,003,410 |
| occlusion_30 | 2,003,413 |

样本实际种子为基础种子加 `sample_order`。因此第 0 张、第 1 张和第 2 张图片分别使用基础种子、基础种子加 1、基础种子加 2。记录文件包含基础种子和样本顺序，可以精确重建遮挡。

## 训练遮挡增强

`--occlusion-augment` 开启后，每个训练 batch 使用以下规则：

1. 使用 `augmentation_seed + epoch × 100000 + batch_index` 创建局部生成器。
2. 以 0.5 概率命中遮挡增强。
3. 命中后随机选择 10% 或 30% 遮挡。
4. 使用种子加 1 生成 Patch 位置。
5. 在标准化后的图像批次上执行遮挡。

增强种子 2718 与测试遮挡种子 3407 分离。验证集与测试集不执行训练增强。

## 遮挡可视化

拼图使用原始 CIFAR-10 图片的标准化版本。`make_grid_images` 反标准化到 `[0, 1]`，并在每个 Patch 边界绘制浅色线条。线条只用于展示，不会输入模型。

每一行展示同一张测试图片，三列依次为 clear、10% 遮挡和 30% 遮挡。标题包含真实类别、预测类别和置信度。

## 单元测试

`tests/test_occlusion.py` 验证：

- 10% 遮挡在 196 个 Patch 中固定选择 20 个。
- 30% 遮挡固定选择 59 个。
- 相同种子产生完全相同的图像和掩码。
- 不同种子产生不同掩码。
- 0% 遮挡保持图像不变。
- 非法比例立即抛出异常。

```bash
python -m unittest tests.test_occlusion -v
```

## 实验记录要求

报告中写明 Patch 大小、网格数量、遮挡 Patch 数量、填充值、随机种子和增强概率。只写“随机遮挡 10%”无法复现实验，也无法证明两组模型使用了相同遮挡图片。
