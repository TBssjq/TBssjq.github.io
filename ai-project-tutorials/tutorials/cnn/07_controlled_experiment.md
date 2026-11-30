# 07 增强与 Dropout 对照实验

## 实验问题

实验检验数据增强与 Dropout 对 CIFAR-10 分类准确率、训练曲线和类别表现的影响。四次训练使用相同数据、相同模型容量、相同优化器、相同随机种子和相同训练轮数，只改变增强与 Dropout 状态。

| 实验名称 | 数据增强 | Dropout | 输出目录名称 |
| --- | --- | --- | --- |
| baseline | 关闭 | 0.0 | `baseline_full_seed42_aug0_dropout000` |
| augment | 开启 | 0.0 | `augment_full_seed42_aug1_dropout000` |
| dropout | 关闭 | 0.3 | `dropout_full_seed42_aug0_dropout030` |
| augment_dropout | 开启 | 0.3 | `augment_dropout_full_seed42_aug1_dropout030` |

增强处理包含随机裁剪和水平翻转。Dropout 位于两个全连接层之间，概率为 0.3。

## 保持不变的条件

- 使用 `full` profile。
- 随机种子为 42。
- 训练样本 45000，验证样本 5000，测试样本 10000。
- 三个卷积块的通道数为 32、64、128。
- 批次大小为 128。
- 学习率为 0.001，weight decay 为 0.0001。
- 优化器为 AdamW。
- 训练 20 个 epoch。
- 最佳模型按验证准确率选择，准确率相同时按验证损失选择。
- 测试预处理、指标计算和输出文件格式一致。

开启增强后，训练批次中的图像内容会变化，模型参数更新路径随之变化。随机种子相同表示随机过程起点一致，不表示不同处理的参数更新轨迹一致。

## 完整运行命令

```bash
cd D:/project/TBssjq.github.io-main/ai-project-tutorials/projects/cnn

python -m cnn_lab train \
  --profile full \
  --run-name baseline \
  --no-augment \
  --no-dropout \
  --output .artifacts/comparison

python -m cnn_lab train \
  --profile full \
  --run-name augment \
  --augment \
  --no-dropout \
  --output .artifacts/comparison

python -m cnn_lab train \
  --profile full \
  --run-name dropout \
  --no-augment \
  --dropout 0.3 \
  --output .artifacts/comparison

python -m cnn_lab train \
  --profile full \
  --run-name augment_dropout \
  --augment \
  --dropout 0.3 \
  --output .artifacts/comparison
```

Smoke 可以先用相同四条命令检查参数组合，把 `--profile full` 改为 `--profile smoke`，并更换输出目录。Smoke 的训练样本数和 epoch 数过少，无法支持正则化效果结论。

## 汇总实验指标

四次训练完成后，读取每个目录中的 `run_metadata.json`，把下列字段填入报告：

- `profile`
- `seed`
- `augment`
- `dropout`
- `epochs`
- `best_epoch`
- `best_validation_accuracy`
- `test_metrics.accuracy`
- `test_metrics.macro_f1`
- `test_metrics.weighted_f1`
- `elapsed_seconds`

| 实验 | 最佳 epoch | 验证准确率 | 测试准确率 | 测试宏平均 F1 | 测试加权 F1 |
| --- | --- | --- | --- | --- | --- |
| baseline | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 |
| augment | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 |
| dropout | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 |
| augment_dropout | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 | 运行后填写 |

测试准确率的差值使用百分点表示。例如 0.80 与 0.83 的差值为 3 个百分点，相对提升为 3.75%。

## 比较训练曲线

打开四次训练的 `training_curves.png`，从四个角度分析。

### 训练损失

观察训练损失是否持续下降、下降速度是否合理、末尾是否出现 NaN 或突然升高。开启 Dropout 后，训练阶段随机丢弃激活，训练损失通常高于相同 epoch 的验证损失。数据增强增加训练样本难度，也可能提高训练损失。

### 验证损失

验证损失持续下降后转为上升，通常表示过拟合。记录每个实验验证损失最低的 epoch，并与最佳验证准确率对应的 epoch 比较。模型选择使用验证准确率优先，因此两个 epoch 可能不同。

### 训练准确率与验证准确率

训练准确率明显高于验证准确率时，检查过拟合。验证准确率长期接近随机水平且训练准确率也较低时，检查欠拟合。数据增强与 Dropout 的目标是缩小训练与验证表现差距，同时保持或提高验证表现。

### 曲线波动

单个 epoch 的波动可能来自随机增强、批次顺序和 Dropout。比较整体趋势与最后若干 epoch 的均值。一次实验只能反映一个随机种子的结果。课程要求完成对照即可；进一步研究可以增加随机种子并报告均值和标准差。

## 比较类别表现

每个训练目录中的 `per_class_metrics.csv` 提供十个类别的 support、precision、recall、F1 和准确率。`evaluation.json` 提供宏平均和加权平均指标。`confusion_matrix.png` 每格显示样本数量与真实类别行百分比。

重点检查：

- 猫、狗、鹿、鸟等外观相近类别是否容易互相混淆。
- 汽车与卡车是否容易混淆。
- 飞机、船、青蛙等类别是否保持较高召回率。
- 增强是否改善弱小类别，还是只提升总体准确率。
- Dropout 是否降低某些类别的 precision 或 recall。
- 是否存在某个类别召回率为零的情况。

总体准确率掩盖类别差异，报告必须同时展示每类准确率或 F1。混淆矩阵可以帮助解释错误来源。不要只选择表现最好的类别截图。

## 过拟合与欠拟合结论

根据真实曲线填写结论：

| 观察 | 可能解释 | 后续处理 |
| --- | --- | --- |
| 训练准确率上升，验证准确率下降 | 过拟合 | 增强、Dropout、weight decay、增加数据 |
| 训练损失较高，验证损失也较高 | 欠拟合或优化不足 | 增加 epoch、调整学习率、检查预处理 |
| 开启 Dropout 后训练损失升高，验证表现改善 | 正则化生效 | 保持设置，检查概率是否过大 |
| 增强后训练损失升高，验证表现改善 | 增强提高训练难度 | 保持设置，检查增强是否改变类别语义 |
| 训练与验证准确率都接近随机水平 | 数据或训练流程异常 | 检查标签、归一化、学习率与参数更新 |
| 验证准确率较高，测试准确率明显下降 | 划分或泛化问题 | 检查数据泄漏、测试预处理与最佳模型选择 |

## 报告中的结果表达

报告应写明实际运行的 profile、样本数、epoch、种子、设备、增强方式、Dropout 概率和指标口径。把测试结果四舍五入到合理小数位，同时保留原始 JSON。

需要避免以下表述：

- 使用 Smoke 准确率说明 Full 模型性能。
- 只报告最高的测试准确率，不报告其他实验。
- 把置信度当作分类准确率。
- 在未运行实验时填写推测数值。
- 根据测试集结果反复修改配置，却仍把测试集称为独立最终评估。
- 只报告宏平均指标，不检查类别表现。

## 实验记录

每次运行目录都包含配置和指标，可以按目录名称对应四次实验。报告引用路径时同时记录 Git 提交版本、软件版本和运行日期。`run_metadata.json` 已保存 PyTorch、torchvision、NumPy 与 Matplotlib 版本。
