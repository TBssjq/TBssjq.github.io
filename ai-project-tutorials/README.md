# AI 项目教程与调试台

本目录包含三个可以独立学习的 AI 项目，以及一个 Bun 网页调试后台。教程默认读者已经具备扎实 C++ 基础，不包含 Python、PyTorch、Gymnasium、Stable-Baselines3 或 Bun 的环境安装与配置。

## 三个项目

### MiniGrid 强化学习

从 `MiniGrid-Empty-5x5-v0` 开始，完成 `MiniGrid-DoorKey-5x5-v0` 的迷宫导航与开门取钥匙。使用 PPO，提供 DQN 对照、三种奖励、三个训练种子、20 回合固定地图评估、成功与失败回放。

- [项目说明](projects/minigrid/README.md)
- [详细教程](tutorials/minigrid/README.md)

### CNN 图像分类

使用 CIFAR-10 训练小型 CNN，完成保存、加载和单张图片预测。对照数据增强与 Dropout，保持其他条件一致，输出训练曲线、测试指标、逐类指标和混淆矩阵。

- [项目说明](projects/cnn/README.md)
- [详细教程](tutorials/cnn/README.md)

### ViT 遮挡分析

加载真实预训练 ViT-B/16，冻结骨干并训练五类 CIFAR-10 分类头。在相同测试图片上比较无遮挡、10% 遮挡和 30% 遮挡，并验证遮挡增强的收益与代价。

- [项目说明](projects/vit/README.md)
- [详细教程](tutorials/vit/README.md)

## 目录职责

- `apps/web/`：Bun 调试后台。
- `projects/minigrid/`：MiniGrid 强化学习项目。
- `projects/cnn/`：CIFAR-10 图像分类项目。
- `projects/vit/`：ViT 图像分类与遮挡分析项目。
- `tutorials/minigrid/`：MiniGrid 详细教程。
- `tutorials/cnn/`：CNN 详细教程。
- `tutorials/vit/`：ViT 详细教程。
- `runs/`：实验输出，已排除 Git。
- `data/`：数据集，已排除 Git。

## 启动网页调试台

```bash
cd apps/web
bun run start
```

默认地址为 `http://127.0.0.1:4173`。

网页支持：

- 提交 MiniGrid、CNN、ViT 真实训练任务。
- 查看运行状态与实时日志。
- 终止正在运行的任务。
- 浏览模型、CSV、JSON、图表、Markdown 和 MP4 文件。
- 上传图片并运行 CNN 或 ViT 预测。
- 在 ViT 预测中选择清晰、10% 遮挡或 30% 遮挡。

后台只监听本机地址，使用固定命令模板，禁止输入任意 shell 命令。上传文件限制为 PNG、JPG、JPEG 和 WebP，最大 10 MB。任务输出统一保存在 `runs/`。

## 常用测试

```bash
cd projects/minigrid
python -m unittest discover -s tests -v
```

```bash
cd projects/cnn
python -m unittest discover -s tests -v
```

```bash
cd projects/vit
python -m unittest discover -s tests -v
```

```bash
cd apps/web
bun test
```

## 实验输出

每次训练使用独立目录。MiniGrid 输出模型、训练日志、逐回合评估、运行元数据、成功与失败回放。CNN 输出最佳模型、训练曲线、测试指标、混淆矩阵和典型案例。ViT 输出最佳模型、训练历史、三种遮挡条件下的逐样本与逐类指标、混淆矩阵和典型案例拼图。

`runs/` 与 `data/` 中的文件由实际运行生成，不进入 Git 提交。提交考核材料时，从实际运行目录中选择完整模型、原始日志和评测结果。

## 使用要求

- 所有结果必须来自真实训练和真实评估。
- 修改奖励、模型或数据方案后，使用相同评估条件复测。
- 保留失败回合和失败回放。
- 报告 AI 辅助范围与本人完成部分。
- 不提交管理口令、环境变量文件、私钥或凭据。
