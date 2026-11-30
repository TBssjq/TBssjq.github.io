# ViT 图像分类与遮挡分析教程

本教程配合 `ai-project-tutorials/projects/vit` 使用。实验选择 CIFAR-10 的 airplane、automobile、bird、cat、deer 五类，加载真实 ImageNet-1K 预训练 `ViT_B_16`，冻结视觉骨干，训练五分类线性头。训练结束后从磁盘重新加载最佳模型，在同一组测试图片上评估清晰图、约 10% Patch 遮挡和约 30% Patch 遮挡。

## 章节

1. [项目拆解与实验设计](01-project-structure.md)
2. [C++ 到 Python 的工程迁移](02-cpp-to-python.md)
3. [ViT 原理与关键张量形状](03-vit-principles.md)
4. [预训练模型与冻结骨干](04-pretrained-backbone.md)
5. [CIFAR-10 数据与 Patch 遮挡实现](05-data-occlusion.md)
6. [训练分类头与模型保存加载](06-training.md)
7. [无遮挡、10% 遮挡、30% 遮挡对照实验](07-occlusion-experiment.md)
8. [遮挡增强的收益与代价](08-augmentation-tradeoffs.md)
9. [报告、PPT、Git 与 AI 辅助边界](09-report-ppt-git.md)

## 完整命令

命令在 `ai-project-tutorials/projects/vit` 目录执行。本教程不包含依赖安装步骤。

```bash
cd ai-project-tutorials/projects/vit
python -m unittest discover -s tests -v
python -m vit_lab train --profile smoke --device cpu --output-dir runs/smoke
python -m vit_lab train --profile full --device cuda --output-dir runs/full_clear
python -m vit_lab train --profile full --device cuda --occlusion-augment --output-dir runs/full_augment
python -m vit_lab evaluate --checkpoint runs/full_clear/best_model.pt --profile full --output-dir runs/full_clear/evaluation --device cuda
python -m vit_lab evaluate --checkpoint runs/full_augment/best_model.pt --profile full --output-dir runs/full_augment/evaluation --device cuda
```

使用 CPU 时将 `--device cuda` 改成 `--device cpu`。使用本地 CIFAR-10 数据时为训练和评估命令添加 `--data-dir /path/to/cifar10`，该目录需要包含 `cifar-10-batches-py`。首次运行会下载真实 CIFAR-10 数据与 ViT 权重，无法下载时应报告阻塞。

## 官方资料

- [torchvision 模型与预训练权重](https://pytorch.org/vision/stable/models.html)：多权重 API、`weights.transforms()`、`TORCH_HOME` 缓存位置与模型许可说明。
- [torchvision.models.vit_b_16](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.vit_b_16.html)：`ViT_B_16_Weights.IMAGENET1K_V1`、224×224 最小输入、330.3 MB 权重和具体预处理参数。

`ViT_B_16_Weights.IMAGENET1K_V1.transforms()` 的官方流程为双线性插值缩放到 256、中心裁剪到 224、转换到 `[0, 1]`，随后使用 mean `[0.485, 0.456, 0.406]` 与 std `[0.229, 0.224, 0.225]` 标准化。项目对 32×32 的 CIFAR-10 图片执行相同流程，单元测试逐元素比较项目输出与官方输出。
