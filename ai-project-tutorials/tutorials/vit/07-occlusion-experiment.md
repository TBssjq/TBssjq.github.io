# 07 无遮挡、10% 遮挡、30% 遮挡对照实验

## 实验条件

| 条件 | 输入 | 每张遮挡 Patch 数 | 基础种子 |
| --- | --- | --- | --- |
| clear | 清晰图片 | 0 | 3407 |
| occlusion_10 | 约 10% Patch 遮挡 | 20 | 1,003,410 |
| occlusion_30 | 约 30% Patch 遮挡 | 59 | 2,003,413 |

三种条件使用同一个检查点、同一组测试图片、相同类别顺序和相同 DataLoader 顺序。每个样本的实际遮挡种子为基础种子加 `sample_order`。`sample_predictions.csv` 同时记录 `condition`、`sample_id` 和 `occlusion_seed`。

## 执行评估

```bash
python -m vit_lab evaluate \
  --checkpoint runs/full_clear/best_model.pt \
  --profile full \
  --data-dir data \
  --output-dir runs/full_clear/evaluation \
  --device cuda
```

遮挡增强模型使用自己的检查点：

```bash
python -m vit_lab evaluate \
  --checkpoint runs/full_augment/best_model.pt \
  --profile full \
  --data-dir data \
  --output-dir runs/full_augment/evaluation \
  --device cuda
```

## 汇总指标

`occlusion_accuracy.csv` 包含以下字段：

| 字段 | 含义 |
| --- | --- |
| `condition` | clear、occlusion_10 或 occlusion_30 |
| `occlusion_ratio` | 0、0.10 或 0.30 |
| `accuracy` | 总体准确率 |
| `macro_precision` | 五类 precision 的宏平均 |
| `macro_recall` | 五类 recall 的宏平均 |
| `macro_f1` | 五类 F1 的宏平均 |
| `support` | 测试样本总数 |
| `occluded_patches_per_image` | 每张图片实际遮挡 Patch 数 |
| `total_patches` | 196 |
| `occlusion_seed` | 条件基础种子 |

报告中的准确率变化可以使用百分点表示：

```text
10% 遮挡准确率变化 = 10% 遮挡准确率 - clear 准确率
30% 遮挡准确率变化 = 30% 遮挡准确率 - clear 准确率
```

将差值乘以 100 后得到百分点。清晰图、10% 遮挡和 30% 遮挡三组柱状图应使用相同纵轴范围，并在图下标注测试样本数。

## 逐类指标

`per_class_metrics.csv` 包含每种条件下每个类别的 precision、recall、F1、support、TP、FP 和 FN。正式报告应给出五类表格，不能只报告总体准确率。

| 类别 | clear F1 | 10% 遮挡 F1 | 30% 遮挡 F1 | 主要混淆类别 | 解释 |
| --- | --- | --- | --- | --- | --- |
| airplane | 从 CSV 填写 | 从 CSV 填写 | 从 CSV 填写 | 从混淆矩阵填写 | 结合典型案例分析 |
| automobile | 从 CSV 填写 | 从 CSV 填写 | 从 CSV 填写 | 从混淆矩阵填写 | 结合典型案例分析 |
| bird | 从 CSV 填写 | 从 CSV 填写 | 从 CSV 填写 | 从混淆矩阵填写 | 结合典型案例分析 |
| cat | 从 CSV 填写 | 从 CSV 填写 | 从 CSV 填写 | 从混淆矩阵填写 | 结合典型案例分析 |
| deer | 从 CSV 填写 | 从 CSV 填写 | 从 CSV 填写 | 从混淆矩阵填写 | 结合典型案例分析 |

逐类分析需要回答三个问题：

1. 哪些类别的 recall 在遮挡后下降最多。
2. 错误主要转移到哪个类别。
3. 类别形状、颜色或背景是否与遮挡位置存在合理联系。

混淆矩阵只能证明类别之间的预测转移，不能单独证明模型关注了某个语义区域。若需要讨论注意力区域，应另外提供可靠的注意力可视化与验证。

## 配对样本分析

三种条件使用相同样本，适合计算配对变化。`sample_predictions.csv` 可按 `sample_id` 合并三行：

```text
clear 正确、10% 错误：说明轻度遮挡已经改变该样本的决策。
clear 正确、30% 错误：说明较严重遮挡改变该样本的决策。
三种条件均正确：模型在该样本上具有遮挡稳定性。
clear 错误：该错误与遮挡无关。
```

项目没有自动输出 McNemar 检验或置信区间。报告可以统计上述配对类别的样本数量，并明确样本规模。小规模 smoke 的 50 张测试图片适合验证流程，不足以支撑稳定的统计结论。

## 典型案例选择规则

`select_typical_cases` 按以下顺序选择最多三个样本，并且同一 `sample_id` 只选择一次：

1. `stable_correct`：三种条件均正确。
2. `error_at_10_percent`：clear 正确、10% 遮挡错误。
3. `error_at_30_percent`：clear 正确、10% 遮挡正确、30% 遮挡错误。
4. `clear_error`：clear 已经错误。

规则按测试样本顺序选取第一个满足条件的图片。选择过程不依据预测置信度挑选“好看”的案例。`typical_cases.csv` 记录 `sample_id`、`sample_order` 和 `reason`。

## 典型案例拼图

`typical_cases.png` 每行对应一个 `sample_id`，三列依次展示 clear、10% 遮挡和 30% 遮挡。图片包含 Patch 边界，标题包含：

- 真实类别。
- 预测类别。
- 预测置信度。

报告应引用拼图文件，并逐行解释预测变化。不能把拼图中的三列误认为三张不同测试图片。

## 混淆矩阵

每个条件保存一张 `confusion_<condition>.png`。行表示真实类别，列表示预测类别。对角线为正确预测数量。

分析步骤：

1. 检查三种条件的 support 是否一致。
2. 找到 clear 矩阵中最大的非对角元素。
3. 比较 10% 和 30% 矩阵中该元素是否增加。
4. 结合逐类 recall 判断错误增加来自哪些真实类别。
5. 使用典型案例解释具体样本。

## 结果报告结构

结果章节按以下顺序呈现：

- 数据规模与类别。
- 最佳 epoch 与验证 macro F1。
- 三种条件的总体 accuracy 与 macro F1。
- 五类逐类指标表。
- 三种条件的混淆矩阵。
- 配对样本变化数量。
- 典型案例拼图与解释。
- 实验限制。

所有数字从 CSV 或 JSON 读取。报告不得填写未运行产生的准确率，也不得将 ImageNet top-1 准确率当作本项目结果。
