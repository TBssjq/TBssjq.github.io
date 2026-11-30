import gymnasium as gym


REWARD_SCHEMES = ("sparse", "step_penalty", "potential")


class RewardShapingWrapper(gym.Wrapper):
    def __init__(self, env, scheme="sparse", gamma=0.99, step_cost=0.01, potential_scale=0.2):
        if scheme not in REWARD_SCHEMES:
            raise ValueError(f"未知奖励方案: {scheme}")
        super().__init__(env)
        self.scheme = scheme
        self.gamma = gamma
        self.step_cost = step_cost
        self.potential_scale = potential_scale
        self.raw_return = 0.0
        self.previous_potential = 0.0

    def _goal_position(self):
        grid = self.unwrapped.grid
        for row in range(grid.height):
            for column in range(grid.width):
                cell = grid.get(column, row)
                if cell is not None and cell.type == "goal":
                    return column, row
        raise ValueError("当前 MiniGrid 地图中没有目标格子")

    def _potential(self):
        agent_column, agent_row = self.unwrapped.agent_pos
        goal_column, goal_row = self._goal_position()
        return -float(abs(agent_column - goal_column) + abs(agent_row - goal_row))

    def reset(self, *, seed=None, options=None):
        observation, info = self.env.reset(seed=seed, options=options)
        self.raw_return = 0.0
        self.previous_potential = self._potential()
        info["episode_raw_return"] = 0.0
        return observation, info

    def step(self, action):
        observation, base_reward, terminated, truncated, info = self.env.step(action)
        self.raw_return += float(base_reward)
        current_potential = self._potential()

        if self.scheme == "sparse":
            reward = float(base_reward)
        elif self.scheme == "step_penalty":
            reward = float(base_reward) - self.step_cost
        else:
            shaping = self.gamma * current_potential - self.previous_potential
            reward = float(base_reward) + self.potential_scale * shaping

        info["base_reward"] = float(base_reward)
        info["shaped_reward"] = float(reward)
        info["potential_before"] = self.previous_potential
        info["potential_after"] = current_potential
        info["episode_raw_return"] = self.raw_return
        info["success"] = bool(terminated and base_reward > 0)
        self.previous_potential = current_potential
        return observation, reward, terminated, truncated, info
