from stable_baselines3.common.callbacks import BaseCallback

from .evaluate import evaluate_model
from .io_utils import append_csv


TRAIN_FIELDS = (
    "timestep", "episode", "reward", "raw_return", "length", "success",
)
EVAL_FIELDS = (
    "timestep", "episodes", "success_count", "failure_count", "success_rate",
    "mean_raw_return", "std_raw_return", "mean_steps", "std_steps",
    "successful_mean_raw_return", "successful_mean_steps",
)


class EpisodeEvaluationCallback(BaseCallback):
    def __init__(self, env_id, max_steps, run_dir, eval_freq, eval_episodes,
                 validation_seed_offset, verbose=0):
        super().__init__(verbose)
        self.env_id = env_id
        self.max_steps = max_steps
        self.run_dir = run_dir
        self.eval_freq = eval_freq
        self.eval_episodes = eval_episodes
        self.validation_seed_offset = validation_seed_offset
        self.last_eval_step = 0
        self.best_score = (-1.0, -float("inf"), -float("inf"))
        self.best_model_path = None
        self.episode_count = 0
        self.train_csv = run_dir / "train_episodes.csv"
        self.eval_csv = run_dir / "evaluations.csv"

    def _on_training_start(self):
        return None

    def _on_step(self):
        infos = self.locals.get("infos", [])
        dones = self.locals.get("dones", [])
        for index, done in enumerate(dones):
            if not done:
                continue
            episode_info = infos[index].get("episode")
            if episode_info is None:
                continue
            self.episode_count += 1
            append_csv(self.train_csv, TRAIN_FIELDS, {
                "timestep": self.num_timesteps,
                "episode": self.episode_count,
                "reward": episode_info["r"],
                "raw_return": infos[index].get("episode_raw_return", ""),
                "length": episode_info["l"],
                "success": infos[index].get("success", ""),
            })

        if self.num_timesteps - self.last_eval_step < self.eval_freq:
            return True

        self.last_eval_step = self.num_timesteps
        summary = evaluate_model(
            self.model,
            self.env_id,
            self.max_steps,
            n_episodes=self.eval_episodes,
            seed_offset=self.validation_seed_offset,
        )
        append_csv(self.eval_csv, EVAL_FIELDS, {"timestep": self.num_timesteps, **summary})
        score = (
            summary["success_rate"],
            summary["successful_mean_raw_return"] if summary["successful_mean_raw_return"] is not None else 0.0,
            -summary["successful_mean_steps"] if summary["successful_mean_steps"] is not None else 0.0,
        )
        if score > self.best_score:
            self.best_score = score
            self.best_model_path = self.run_dir / "best_model.zip"
            self.model.save(self.best_model_path)
        return True
