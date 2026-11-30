# 06 训练分类头与模型保存加载

## 训练命令

```bash
python -m vit_lab train --profile smoke --device cpu --output-dir runs/smoke
```

full 实验使用：

```bash
python -m vit_lab train --profile full --device cuda --output-dir runs/full_clear
```

命令行可以覆盖 JSON 中的 epoch、batch size 和学习率：

```bash
python -m vit_lab train --profile full --epochs 8 --batch-size 32 --learning-rate 0.001 --output-dir runs/custom
```

`--data-dir` 指定本地 CIFAR-10 根目录。`--config` 指定自定义 JSON。`--device cpu` 或 `--device cuda` 明确选择设备。

## 训练循环

`run_epoch` 同时支持训练和验证。训练时执行以下步骤：

```python
logits = model(images)
loss = criterion(logits, targets)
optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
```

分类头使用 `nn.CrossEntropyLoss`，优化器使用 AdamW。损失函数接收未经 softmax 的 logits。`zero_grad(set_to_none=True)` 清理上一批次的梯度引用。

验证时不执行反向传播和参数更新。验证集只包含清晰图片，用于选择最佳 epoch。每个 epoch 的训练损失、训练准确率、训练 macro F1、验证损失、验证准确率、验证 macro F1、学习率和耗时写入 `training_history.csv`。

## 最佳模型选择

项目以验证集 macro F1 作为选择标准。macro F1 对每个类别等权，适合类别均衡但语义难度不同的任务。每次验证 macro F1 提高时，立即覆盖 `best_model.pt`。

`run_summary.json` 记录：

- `best_epoch`：验证 macro F1 最高的 epoch。
- `best_validation_macro_f1`：对应的验证分数。
- `weights`：真实权重名称。
- `pretrained_weight_url`：权重下载地址。
- `trainable_parameters`：3845。
- `total_parameters`：包含替换分类头之后的参数量。
- `history`：完整训练记录。

测试集不参与最佳 epoch 选择。

## 指标定义

设真正例为 TP，假正例为 FP，假反例为 FN：

```text
precision = TP / (TP + FP)
recall = TP / (TP + FN)
F1 = 2 × precision × recall / (precision + recall)
accuracy = 正确预测数 / 样本总数
macro F1 = 五个类别 F1 的算术平均
```

分母为 0 时，项目将该类别指标记为 0。`metrics.py` 从真实标签与预测索引构造混淆矩阵，再计算全部指标。混淆矩阵行表示真实类别，列表示预测类别。

## 保存检查点

`save_checkpoint` 保存以下内容：

```python
checkpoint = {
    "format_version": 1,
    "state_dict": model.state_dict(),
    "config": config.to_dict(),
    "epoch": epoch,
    "validation_macro_f1": validation_f1,
}
torch.save(checkpoint, path)
```

完整 `state_dict` 包含骨干与分类头。配置文件包含类别顺序、图像尺寸、Patch 大小和随机种子。保存类别顺序可以避免加载后将输出索引对应到错误类别。

## 从磁盘加载

训练结束后，`train_model` 调用 `evaluate_checkpoint`。评估入口执行：

```python
model, checkpoint = load_checkpoint(path, device)
```

`load_checkpoint` 使用 `weights=None` 创建真实 ViT 架构，然后执行 `load_state_dict`。这一过程不访问预训练权重下载地址。模型切换到评估模式后，输出用于三种遮挡条件的测试。

独立评估命令：

```bash
python -m vit_lab evaluate \
  --checkpoint runs/full_clear/best_model.pt \
  --profile full \
  --output-dir runs/full_clear/evaluation \
  --device cuda
```

`--profile` 提供默认配置，检查点中的类别与图像参数会覆盖对应默认值。`--data-dir` 必须指向与训练时相同的 CIFAR-10 数据，否则测试样本无法对应。

## 验证保存加载

`tests/test_model.py` 使用真实 ViT 架构和 `weights=None`，在测试目录内创建临时检查点，比较保存前与加载后的 logits。测试不下载权重。临时目录位于 `projects/vit/tests`，测试结束后自动删除。

```bash
python -m unittest tests.test_model -v
```

## 常见运行问题

| 现象 | 检查位置 | 处理方式 |
| --- | --- | --- |
| CIFAR-10 下载失败 | 网络与数据目录 | 提前准备真实数据，使用 `--data-dir` |
| 权重下载失败 | 网络与 torchvision 缓存 | 提前准备官方权重文件 |
| CUDA 报错 | 设备可用性 | 改用 `--device cpu` |
| 内存不足 | batch size 与设备 | 降低 `--batch-size`，保持其他参数记录 |
| 检查点类别不匹配 | `config.classes` | 核对训练配置与加载配置 |
| 输出准确率异常 | 标签映射与预处理 | 核对五类索引、ImageNet 均值与标准差 |

如果训练尚未产生 `best_model.pt`，评估命令会直接报告文件错误。不能使用随机模型输出代替真实实验结果。

## 训练完成检查

- CSV 行数等于 epoch 数。
- 每个 epoch 的 loss 为有限数值。
- 验证准确率与 macro F1 来自完整验证集。
- `best_model.pt` 存在且能够独立加载。
- 自动评估产生三种条件的汇总指标。
- `evaluation.json` 中 `loaded_from_disk` 为 `true`。
