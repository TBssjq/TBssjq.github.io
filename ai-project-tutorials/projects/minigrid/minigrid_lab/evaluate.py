import json
from pathlib import Path

import numpy as np
from moviepy import ImageSequenceClip

from .envs import make_env
from .io_utils import write_csv


ACTION_NAMES = ("left", "right", "forward", "pickup", "drop", "toggle", "done")
EVALUATION_FIELDS = (
    "episode", "seed", "success", "steps", "raw_return", "terminated", "truncated",
    *ACTION_NAMES, "unique_positions", "carrying_steps", "open_door_steps",
    "positions_json", "video",
)


def _behavior_state(env):
    unwrapped = env.unwrapped
    open_doors = 0
    for row in range(unwrapped.grid.height):
        for column in range(unwrapped.grid.width):
            cell = unwrapped.grid.get(column, row)
            if cell is not None and cell.type == "door" and cell.is_open:
                open_doors += 1
    return {
        "position": tuple(int(value) for value in unwrapped.agent_pos),
        "carrying": unwrapped.carrying is not None,
        "open_doors": open_doors,
    }


def _save_video(frames, path, fps):
    if len(frames) == 1:
        frames = frames * 2
    clip = ImageSequenceClip(frames, fps=fps)
    clip.write_videofile(str(path), fps=fps, codec="libx264", audio=False, logger=None)
    clip.close()


def evaluate_model(model, env_id, max_steps, n_episodes=20, seed_offset=20000,
                   output_csv=None, replay_dir=None, failure_limit=3, success_limit=1, video_fps=8):
    record_video = replay_dir is not None
    if record_video:
        Path(replay_dir).mkdir(parents=True, exist_ok=True)
    env = make_env(
        env_id,
        reward_scheme="sparse",
        max_steps=max_steps,
        render_mode="rgb_array" if record_video else None,
    )
    rows = []
    failure_rows = []
    failure_count = 0
    success_count = 0
    replay_rows = []

    try:
        for episode in range(n_episodes):
            seed = seed_offset + episode
            observation, _ = env.reset(seed=seed)
            frames = [env.render()] if record_video else []
            action_counts = {name: 0 for name in ACTION_NAMES}
            positions = set()
            carrying_steps = 0
            open_door_steps = 0
            raw_return = 0.0
            steps = 0
            terminated = False
            truncated = False

            while not (terminated or truncated):
                state = _behavior_state(env)
                positions.add(state["position"])
                carrying_steps += int(state["carrying"])
                open_door_steps += int(state["open_doors"] > 0)

                action, _ = model.predict(observation, deterministic=True)
                action = int(action)
                action_counts[ACTION_NAMES[action]] += 1
                observation, reward, terminated, truncated, info = env.step(action)
                raw_return += float(reward)
                steps += 1
                if record_video:
                    frames.append(env.render())

            success = bool(terminated and raw_return > 0)
            video_name = ""
            if record_video and not success and failure_count < failure_limit:
                failure_count += 1
                video_name = f"failure_episode_{episode:02d}_seed_{seed}.mp4"
                _save_video(frames, Path(replay_dir) / video_name, video_fps)
            elif record_video and success and success_count < success_limit:
                success_count += 1
                video_name = f"success_episode_{episode:02d}_seed_{seed}.mp4"
                _save_video(frames, Path(replay_dir) / video_name, video_fps)

            row = {
                "episode": episode,
                "seed": seed,
                "success": int(success),
                "steps": steps,
                "raw_return": raw_return,
                "terminated": int(terminated),
                "truncated": int(truncated),
                **action_counts,
                "unique_positions": len(positions),
                "carrying_steps": carrying_steps,
                "open_door_steps": open_door_steps,
                "positions_json": json.dumps(sorted(positions), ensure_ascii=False),
                "video": video_name,
            }
            rows.append(row)
            if video_name:
                replay_rows.append(row)
            if not success:
                failure_rows.append(row)
    finally:
        env.close()

    if output_csv is not None:
        write_csv(output_csv, EVALUATION_FIELDS, rows)
    if replay_dir is not None:
        Path(replay_dir).mkdir(parents=True, exist_ok=True)
        write_csv(Path(replay_dir) / "failures.csv", EVALUATION_FIELDS, failure_rows)
        write_csv(Path(replay_dir) / "replays.csv", EVALUATION_FIELDS, replay_rows)

    successes = np.asarray([row["success"] for row in rows], dtype=np.float64)
    returns = np.asarray([row["raw_return"] for row in rows], dtype=np.float64)
    lengths = np.asarray([row["steps"] for row in rows], dtype=np.float64)
    successful_mask = successes > 0
    successful_returns = returns[successful_mask]
    successful_lengths = lengths[successful_mask]
    return {
        "episodes": n_episodes,
        "success_count": int(successes.sum()),
        "failure_count": len(failure_rows),
        "success_rate": float(successes.mean()),
        "mean_raw_return": float(returns.mean()),
        "std_raw_return": float(returns.std()),
        "mean_steps": float(lengths.mean()),
        "std_steps": float(lengths.std()),
        "successful_mean_raw_return": float(successful_returns.mean()) if successful_returns.size else None,
        "successful_mean_steps": float(successful_lengths.mean()) if successful_lengths.size else None,
    }
