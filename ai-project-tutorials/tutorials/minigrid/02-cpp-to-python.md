# 02 从 C++ 过渡到 Python 实现

## 类型与容器

C++ 中的 `std::vector` 在 Python 中通常使用列表或 NumPy 数组。MiniGrid 图像使用 NumPy 数组，神经网络张量使用 PyTorch Tensor。

```python
positions = []
positions.append((1, 2))
image = observation["image"]
tensor = torch.as_tensor(image).float() / 255.0
```

图像进入卷积网络前转换为浮点数并除以 255，使输入范围变为 `[0, 1]`。

## 对象与生命周期

Python 使用 `with` 或 `try/finally` 管理需要释放的资源。本项目在训练结束后关闭环境：

```python
train_env = make_train_env(...)
try:
    model.learn(...)
finally:
    train_env.close()
```

环境包含渲染窗口、随机数状态和底层资源，训练或评估结束后需要关闭。

## 接口与实现

`make_env` 负责创建带奖励塑形的 MiniGrid 环境，`make_train_env` 在其外层增加 `Monitor` 和 `DummyVecEnv`。

```mermaid
flowchart LR
    A[MiniGrid 环境] --> B[奖励包装]
    B --> C[观察包装]
    C --> D[Monitor]
    D --> E[DummyVecEnv]
    E --> F[PPO 或 DQN]
```

奖励包装修改每步奖励，并在 `info` 中保留原始奖励。观察包装过滤文本字段并转换图像维度。`Monitor` 记录回合长度和回合奖励。`DummyVecEnv` 提供批量观察。

## 动态类型与边界检查

Python 在运行时会检查参数类型。网页后端使用 TypeScript，在提交任务前检查算法、地图、奖励和种子范围；Python 在配置读取、模型创建和文件输出位置检查关键条件。

```python
if scheme not in REWARD_SCHEMES:
    raise ValueError(f"未知奖励方案: {scheme}")
```

错误在发生位置直接抛出，避免使用默认值掩盖配置问题。

## 文件与数据

项目使用 `pathlib.Path` 处理文件路径，使用标准库 `csv` 与 `json` 保存结构化结果。训练日志保留原始数值，图表由汇总程序读取这些数值生成。

```python
run_dir = Path(output_root) / run_id
if run_dir.exists():
    raise FileExistsError(f"输出目录已存在: {run_dir}")
```

独立目录可以防止一次新实验覆盖之前的模型、日志和视频。

## 测试习惯

每个核心模块都提供单元测试。奖励测试检查公式，网络测试检查输出形状与梯度，评估测试检查固定种子可复现性和 20 回合 CSV。

```bash
python -m unittest discover -s tests -v
```

修改奖励系数、网络结构或评估逻辑后，应先运行测试，再运行真实短实验。
