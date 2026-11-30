# 03 观察、动作、奖励与结束条件

## Empty 环境

`MiniGrid-Empty-5x5-v0` 是一个随机生成起点、终点和围墙的 5×5 迷宫。智能体需要移动到绿色目标格子。

```python
from minigrid_lab.envs import make_env

env = make_env("MiniGrid-Empty-5x5-v0", reward_scheme="sparse", max_steps=64)
observation, info = env.reset(seed=10000)
print(observation["image"].shape)
print(observation["direction"])
```

包装后的图像形状为 `(3, 7, 7)`。7×7 视图以智能体为中心，包含周围地图信息。三个通道分别表示物体编号、颜色编号和状态编号。

## DoorKey 环境

`MiniGrid-DoorKey-5x5-v0` 包含钥匙、门和目标。智能体必须完成行为链：

```mermaid
flowchart LR
    A[寻找钥匙] --> B[移动到钥匙格子]
    B --> C[执行 pickup]
    C --> D[携带钥匙移动到门]
    D --> E[执行 toggle 开门]
    E --> F[穿过门并到达目标]
```

拿到钥匙后，如果执行 `drop`，就需要重新拾取。门关闭时无法通过。智能体到达目标后回合成功结束。

## 方向字段

`direction` 的取值与方向对应关系为：

- `0`：向右。
- `1`：向下。
- `2`：向左。
- `3`：向上。

`left` 与 `right` 改变朝向，`forward` 沿当前朝向移动。方向特征是网络判断前进方向的重要输入。

## 七种动作

| 数值 | 名称 | 作用 |
| ---: | --- | --- |
| 0 | left | 向左转 |
| 1 | right | 向右转 |
| 2 | forward | 向前移动一格 |
| 3 | pickup | 拾取当前格子物体 |
| 4 | drop | 放下当前携带物体 |
| 5 | toggle | 打开或关闭门 |
| 6 | done | 结束当前动作 |

## 奖励

Empty 与 DoorKey 使用相同的稀疏成功奖励：

- 到达目标：原始奖励为 `1 - 0.9 × step_count / max_steps`。
- 其他步骤：原始奖励为 `0`。
- 失败或截断：没有成功奖励。

成功奖励会随回合步数增加而降低。Empty 的 `max_steps=64`，DoorKey 的 `max_steps=160`。

`terminated=True` 表示任务达到终止条件。DoorKey 中到达目标会触发成功终止。`truncated=True` 表示达到最大步数，通常用于限制单回合长度。

## 回合信息

奖励包装在 `info` 中写入：

- `base_reward`：环境原始奖励。
- `shaped_reward`：训练使用的奖励。
- `episode_raw_return`：当前回合累计原始回报。
- `success`：是否成功终止。
- `potential_before` 与 `potential_after`：势函数塑形使用的前后状态值。

最终评估使用 `base_reward` 或稀疏包装后的奖励统计原始回报，不使用训练奖励。

## 随机地图与固定种子

`env.reset(seed=...)` 决定地图生成。训练使用种子 `0`、`1`、`2`，周期验证使用种子 `10000` 到 `10019`，最终测试使用种子 `20000` 到 `20019`。不同训练种子探索不同地图，所有模型在相同验证地图和相同测试地图上接受评估。测试地图不参与最佳模型选择。

## 渲染与回放

评估时设置 `render_mode="rgb_array"`，每一步获得一张 RGB 图像。成功回合与失败回合分别保存为 MP4，便于逐帧分析转向、拾取、开门和绕路行为。
