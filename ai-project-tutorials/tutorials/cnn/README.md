# 使用 PyTorch 完成 CIFAR-10 图像分类

本教程围绕 `ai-project-tutorials/projects/cnn` 中的可运行项目展开。项目使用真实 torchvision CIFAR-10 数据，完成数据加载、训练、验证、最佳模型保存、模型加载、测试集评估与单张图片预测。项目包含数据增强与 Dropout 的四组对照实验，并输出可直接用于课程报告和 PPT 的图表。

学习者需要具备 C++ 基础。章节会使用容器、类、函数、引用、编译与链接等熟悉概念说明 Python 和 PyTorch 的运行方式。本文不包含 Python、PyTorch 或 CUDA 的环境安装与配置步骤。

## 章节

1. [项目拆解](01_project_structure.md)：目录职责、运行流程、数据划分与产物。
2. [从 C++ 到 Python](02_cpp_to_python.md)：语言概念对应关系与自动求导。
3. [CNN 原理](03_cnn_principles.md)：卷积、激活、池化、全连接、BatchNorm 与损失函数。
4. [数据管道](04_data_pipeline.md)：CIFAR-10、分层验证集、预处理、增强与随机种子。
5. [模型代码逐段解释](05_model_walkthrough.md)：卷积块、维度变化、Dropout 与模型保存加载。
6. [训练、保存与加载](06_training_checkpoint.md)：训练循环、最佳模型选择、评估与预测命令。
7. [增强与 Dropout 对照实验](07_controlled_experiment.md)：四组实验、曲线比较、类别表现与拟合分析。
8. [评估、报告与 PPT](08_evaluation_report.md)：指标口径、后端接入、常见错误、提交清单与 AI 辅助边界。

## 开始运行

```bash
cd D:/project/TBssjq.github.io-main/ai-project-tutorials/projects/cnn
python -m unittest discover -s tests -v
python -m cnn_lab train --profile smoke --output .artifacts/smoke --device cpu
```

第一次训练会下载真实 CIFAR-10 数据。Smoke 只检查代码链路，课程结果使用 `full` profile 的四组对照实验。

## 参考资料

- [PyTorch 官方 CIFAR-10 分类教程](https://pytorch.org/tutorials/beginner/blitz/cifar10_tutorial.html)：官方数据加载、网络定义、交叉熵、SGD、训练循环、保存加载与测试流程。
- [torchvision transforms 文档](https://docs.pytorch.org/vision/stable/transforms.html)：图像张量形状、数值范围、`Compose`、`RandomCrop`、`RandomHorizontalFlip`、`ToDtype` 与 `Normalize` 的定义。
