# 03 ViT 原理与关键张量形状

## Patch 切分

ViT 将图像切分成固定大小的正方形 Patch。项目输入为 224×224，Patch 为 16×16，因此每个方向有 `224 / 16 = 14` 个 Patch，总数为 `14 × 14 = 196`。

每个 Patch 包含 `3 × 16 × 16 = 768` 个数值。模型使用卷积核 `16×16`、步长 16 的 `Conv2d` 将这些数值投影到 768 维特征空间。卷积操作与展平后使用共享线性投影在数学上等价。

| 阶段 | 张量形状 | 含义 |
| --- | --- | --- |
| 输入图像批次 | `(B, 3, 224, 224)` | B 张 RGB 图片 |
| 卷积 Patch 投影 | `(B, 768, 14, 14)` | 每个空间位置一个 768 维特征 |
| 空间维度展平 | `(B, 768, 196)` | 保留通道维度 |
| 转置为 Token 序列 | `(B, 196, 768)` | 196 个图像 Token |
| 加入 class token | `(B, 197, 768)` | 196 个图像 Token 加 1 个分类 Token |
| 加入位置编码 | `(B, 197, 768)` | 形状不变 |
| Encoder 输出 | `(B, 197, 768)` | 每个 Token 融合全局信息 |
| 取 class token | `(B, 768)` | 整图分类特征 |
| 新分类头 | `(B, 5)` | 五个类别的 logits |
| softmax 概率 | `(B, 5)` | 每张图片的类别概率 |

## Token

Token 是 Transformer 处理的基本序列元素。图像 Patch 经过投影后成为一个 Token。Token 包含特征数值，不直接保存原始像素。一个 Token 可以表示局部纹理，也可以经过多层自注意力融合其他位置的信息。

class token 是可学习参数，形状为 `(1, 1, 768)`。它会在每个 batch 中扩展为 `(B, 1, 768)`，并放在图像 Token 前面。class token 不来自任何图像区域，它的作用是通过自注意力收集整图信息，并供最终分类头使用。

## 位置编码

Patch 投影使用固定步长卷积。卷积本身能够区分局部邻域，但打乱 Token 顺序后，自注意力需要额外信息恢复空间关系。项目使用可学习位置编码，形状为 `(1, 197, 768)`，与加入 class token 后的序列逐元素相加。

```python
# tokens: (B, 196, 768)
class_tokens = model.class_token.expand(tokens.shape[0], -1, -1)
# class_tokens: (B, 1, 768)
tokens = torch.cat((class_tokens, tokens), dim=1)
# tokens: (B, 197, 768)
tokens = tokens + model.encoder.pos_embedding
# tokens: (B, 197, 768)
```

位置编码与骨干一起冻结。输入尺寸发生变化时，序列长度可能改变，位置编码需要与新的 Token 数量匹配。项目将输入固定为 224×224。

## 自注意力

每个 Token 先通过 LayerNorm，再生成 Query、Key、Value。项目 ViT-B/16 的隐藏维度为 768，注意力头数为 12，每个头的维度为 `768 / 12 = 64`。

```text
Attention(Q, K, V) = softmax(QKᵀ / sqrt(d_k)) V
```

- Query 表示当前 Token 要检索的信息。
- Key 表示其他 Token 提供的索引。
- Value 表示其他 Token 实际传递的内容。
- `d_k = 64`，缩放因子用于控制点积数值范围。
- 输出形状保持 `(B, 197, 768)`，再经过投影、残差连接、LayerNorm、MLP 和第二次残差连接。

项目使用 12 层 EncoderBlock。每层 MLP 将 768 维扩展到 3072 维，再投影回 768 维。由于分类头训练只更新 3845 个参数，12 层 Encoder 的特征提取能力保持稳定。

## 遮挡与 Token 的对应关系

项目遮挡作用于完整 Patch。10% 遮挡选择 20 个 Patch，30% 遮挡选择 59 个 Patch。被遮挡 Patch 在标准化空间中填充 0，对应 ImageNet 三个通道的均值，因此显示为灰色。

| 条件 | 遮挡比例 | 遮挡 Patch 数 | 剩余图像 Patch 数 |
| --- | --- | --- | --- |
| clear | 0 | 0 | 196 |
| occlusion_10 | 约 10% | 20 | 176 |
| occlusion_30 | 约 30% | 59 | 137 |

class token 与位置编码始终保留。遮挡改变图像 Token 的内容，不删除 Token。Transformer 的序列长度在三种条件下均为 197。

## 分类头

torchvision 原始分类头输出 1000 个 ImageNet 类别。项目将 `model.heads` 替换为 `nn.Linear(768, 5)`。logits 形状为 `(B, 5)`，softmax 后每一行概率之和为 1。

```python
model.heads = nn.Sequential(nn.Linear(model.hidden_dim, 5))
```

预测类别使用概率最大项：

```python
probabilities = model(images).softmax(dim=1)
predictions = probabilities.argmax(dim=1)
confidence = probabilities.gather(1, predictions.unsqueeze(1)).squeeze(1)
```

## 形状验证测试

`tests/test_model.py` 使用 `weights=None` 创建真实 ViT-B/16 架构，检查卷积输出、Token 序列、class token、位置编码和分类 logits 的形状。测试不下载权重，也不生成替代模型。

```bash
python -m unittest tests.test_model -v
```

## 面试与报告中的解释

报告需要说明 224、16、14、196、768、12、197 和 5 的来源。张量形状表可以放在方法章节。遮挡分析需要明确被遮挡的是图像 Patch，class token 始终参与计算，三种条件的序列长度保持一致。
