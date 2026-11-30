# 09 报告、PPT、Git 与 AI 辅助边界

## 报告结构

报告建议包含以下章节：

1. 实验目标与五类任务定义。
2. ViT 原理、Patch 切分与关键张量形状。
3. 预训练权重、冻结骨干与分类头。
4. CIFAR-10 固定子集与遮挡实现。
5. 训练配置、保存加载与评估方法。
6. 清晰图、10% 遮挡、30% 遮挡结果。
7. 遮挡增强的收益与代价。
8. 典型案例、限制与结论。
9. 本人完成部分与 AI 辅助说明。

方法章节需要包含输入 224×224、Patch 16×16、网格 14×14、196 个图像 Patch、768 维隐藏特征、12 层 Encoder、12 个注意力头、class token 和五类输出。遮挡部分写明每张图片 20 或 59 个 Patch，以及测试种子 3407。

## 数字来源

| 报告内容 | 来源文件 |
| --- | --- |
| 训练曲线 | `training_history.csv` |
| 权重、参数量、最佳 epoch | `run_summary.json` |
| 三种条件准确率与 macro F1 | `occlusion_accuracy.csv` |
| 逐类 precision、recall、F1 | `per_class_metrics.csv` |
| 配对变化与错误样本 | `sample_predictions.csv` |
| 类别混淆 | `confusion_*.png` |
| 典型案例 | `typical_cases.png`、`typical_cases.csv` |
| 完整指标结构 | `evaluation.json` |

报告中的每个数字应能追溯到文件与字段。smoke 和 full 结果分开命名。没有实际运行时，相应位置保留说明，不能填写推测数值。

## 图表建议

- 训练曲线：横轴为 epoch，纵轴为 loss；另图绘制 accuracy 与 macro F1。
- 遮挡准确率：三个柱分别表示 clear、10%、30%，标注样本总数。
- 增强对照：每组三个柱表示两个模型的三种条件。
- 逐类指标：五类分组的 F1 柱状图或热力图。
- 混淆矩阵：使用项目生成的三张 PNG。
- 典型案例：直接使用 `typical_cases.png`，保持每行样本一致。

图表标题说明 profile、数据集和条件。坐标轴使用中文或英文完整词语。图例注明模型是否使用遮挡增强。

## PPT 页面安排

| 页码 | 内容 | 主要材料 |
| --- | --- | --- |
| 1 | 题目、姓名、课程 | 项目名称与五类标签 |
| 2 | 任务与实验问题 | 分类目标与遮挡目标 |
| 3 | ViT 结构与张量形状 | 第 03 章形状表 |
| 4 | 预训练与冻结策略 | 3845 个可训练参数 |
| 5 | 数据与遮挡方法 | Patch 网格、种子、20/59 个 Patch |
| 6 | 训练与保存加载 | 超参数表、训练曲线 |
| 7 | 三种条件总体结果 | 准确率与 macro F1 图 |
| 8 | 逐类结果与混淆矩阵 | 五类指标、三张混淆矩阵 |
| 9 | 遮挡增强收益与代价 | 两模型对照、耗时 |
| 10 | 典型案例 | 典型拼图与逐行解释 |
| 11 | 限制与结论 | 样本规模、冻结骨干、遮挡规则 |
| 12 | 本人完成与 AI 辅助边界 | 工作记录与验证材料 |

PPT 中保留测试样本数、遮挡 Patch 数和随机种子。典型案例必须来自实际 `typical_cases.csv`，不能使用网络图片替代测试样本。

## 复现材料

提交内容包括：

- `projects/vit/vit_lab/` 全部 Python 包文件。
- `projects/vit/configs/default.json`。
- `projects/vit/tests/` 单元测试。
- `projects/vit/README.md` 与 `.gitignore`。
- `tutorials/vit/README.md` 和第 01 到 09 章。
- 实验报告、PPT 和必要的截图。

`projects/vit/data/` 与 `projects/vit/runs/` 已写入 `.gitignore`。CIFAR-10、预训练权重、模型检查点和实验输出体积较大，通常不进入代码仓库。需要分享结果时，提交 CSV、JSON 与 PNG，并单独说明获取数据的官方来源。模型权重有自身许可，发布前应阅读 torchvision 模型文档中的许可提示。

## Git 操作范围

以下命令由项目使用者在需要提交时执行。它们限定在 ViT 项目与教程路径：

```bash
git status --short
git diff -- ai-project-tutorials/projects/vit ai-project-tutorials/tutorials/vit
git add ai-project-tutorials/projects/vit/vit_lab ai-project-tutorials/projects/vit/configs ai-project-tutorials/projects/vit/tests ai-project-tutorials/projects/vit/README.md ai-project-tutorials/projects/vit/.gitignore ai-project-tutorials/tutorials/vit
git commit -m "feat: add ViT classification and occlusion lab"
```

提交前检查暂存内容，确认没有数据、权重、缓存和密钥。不要使用 `git add .` 将其他目录的修改带入本次提交。若需撤销文件修改，使用文件编辑工具手动恢复，并按当前文件内容重新检查。

## AI 辅助边界

AI 可以协助完成代码框架、教程初稿、单元测试设计、命令整理、图表说明和报告语言润色。AI 生成内容需要逐项阅读和运行验证。

以下工作应由本人完成并能够解释：

- 选择三个到五个类别，说明选择理由。
- 解释 Patch、Token、位置编码、自注意力和 class token。
- 核对张量形状、标签映射和预处理参数。
- 实际运行测试、smoke 或 full，并记录阻塞。
- 从 CSV 与 JSON 读取真实结果。
- 选择并解释典型案例。
- 分析遮挡增强对清晰图片和遮挡图片的影响。
- 说明数据、权重和实验限制。
- 对最终提交的代码、报告和 PPT 负责。

## 验证记录模板

| 项目 | 记录内容 |
| --- | --- |
| Python 版本 | 实际版本 |
| PyTorch 版本 | 实际版本 |
| torchvision 版本 | 实际版本 |
| 设备 | CPU 或 CUDA 型号 |
| 单元测试 | 命令、通过数量、失败信息 |
| smoke | 输出目录、运行状态、阻塞原因 |
| full | 输出目录、运行状态、最佳 epoch |
| 遮挡评估 | 三种条件 support、实际遮挡 Patch 数 |
| 增强对照 | 两次运行配置、耗时与结果差异 |
| 阻塞 | 数据下载、权重下载或硬件限制 |

无法访问 CIFAR-10 或预训练权重时，记录真实错误与已完成的离线测试。单元测试通过不能代替 smoke 或 full 的真实运行结果。
