# 04 PPO 与网络结构

## PPO 的角色

PPO 根据当前策略收集一批轨迹，再使用这些轨迹更新策略。策略网络输出动作概率，价值网络估计状态价值。更新时通过概率比与裁剪目标限制策略变化幅度。

一次更新包含：

1. 使用当前策略与环境交互，收集固定长度轨迹。
2. 使用价值网络和奖励计算优势估计。
3. 对同一批轨迹执行多轮梯度更新。
4. 使用裁剪目标限制策略变化。
5. 重复收集与更新，直到达到目标训练步数。

## MultiInputPolicy

MiniGrid 观察是字典，因此使用 `MultiInputPolicy`。该策略可以分别处理图像与离散方向，再将特征拼接。

```python
policy_kwargs = {
    "features_extractor_class": MiniGridFeaturesExtractor,
    "features_extractor_kwargs": {"features_dim": 128},
    "normalize_images": False,
}
```

图像已经在特征提取器内部除以 255，因此关闭 SB3 的自动图像归一化，避免重复处理。

## 特征提取器

`minigrid_lab/networks.py` 使用三层卷积：

```text
图像 (B, 3, 7, 7)
→ Conv2d(3, 16, 2) + ReLU
→ Conv2d(16, 32, 2) + ReLU
→ Conv2d(32, 64, 2) + ReLU
→ Flatten
→ 拼接方向特征
→ Linear + ReLU
→ 128 维特征
```

卷积核大小为 2，可以逐步提取墙体、门、钥匙和目标等局部结构。全连接层把地图特征与方向特征组合为策略和价值网络共用的表示。

## 方向特征

SB3 会将离散方向转换为独热编码。特征提取器使用线性层将四维独热编码投影为八维特征。

```python
direction = observations["direction"]
if direction.ndim == 3:
    direction = direction.squeeze(1)
if direction.ndim == 1 or direction.shape[-1] != 4:
    direction = F.one_hot(direction.long().reshape(-1), num_classes=4)
direction_features = self.direction_projection(direction.float())
```

这段处理同时支持单个观察与批量观察。

## 策略头与价值头

128 维特征进入两个分支：

- 策略头输出七个动作的 logits，经过 softmax 得到动作概率。
- 价值头输出当前状态的标量价值。

PPO 训练时，策略头计算动作 log probability，价值头计算价值预测。评估时使用确定性动作选择，减少随机性对结果的影响。

## 为什么先学习 Empty

Empty 只需要理解朝向、移动和目标位置，可以快速验证观察转换、网络输入、奖励和成功判定。掌握这些内容后，DoorKey 增加拾取与开门动作，问题复杂度来自更长的行为链和更稀疏的成功反馈。

## 网络测试

```bash
python -m unittest tests.test_models -v
```

测试创建真实环境，将观察输入特征提取器，检查输出形状为 `(1, 32)`，并执行反向传播确认卷积层获得梯度。
