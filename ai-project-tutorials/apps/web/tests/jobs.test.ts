import { describe, expect, test } from "bun:test";
import { resolve } from "node:path";
import { RUNS_ROOT, allowedUploadExtension, buildCommand, safeRunPath } from "../src/jobs";

describe("任务命令", () => {
  test("MiniGrid 单项训练使用固定参数", () => {
    const output = resolve(RUNS_ROOT, "minigrid/test");
    const result = buildCommand({
      project: "minigrid",
      action: "train",
      options: { profile: "smoke", algorithm: "PPO", environment: "empty", reward: "potential", seed: 3 },
    }, output);
    expect(result.command).toEqual([
      "python", "-m", "minigrid_lab.train", "--profile", "smoke", "--output", output,
      "--algorithm", "PPO", "--env", "empty", "--reward", "potential", "--seed", "3",
    ]);
  });

  test("CNN 预测使用检查点参数", () => {
    const output = resolve(RUNS_ROOT, "cnn/test");
    const checkpoint = resolve(RUNS_ROOT, "cnn/model/best_model.pt");
    const image = resolve(RUNS_ROOT, "uploads/test.png");
    const result = buildCommand({
      project: "cnn",
      action: "predict",
      options: { model: "cnn/model/best_model.pt", image: "uploads/test.png" },
    }, output);
    expect(result.command).toEqual([
      "python", "-m", "cnn_lab.predict", "--checkpoint", checkpoint,
      "--image", image, "--output-dir", output,
    ]);
  });

  test("ViT 训练和遮挡预测使用实际命令行参数", () => {
    const output = resolve(RUNS_ROOT, "vit/test");
    const training = buildCommand({
      project: "vit",
      action: "train",
      options: { profile: "smoke", seed: 2, occlusionAugment: true },
    }, output);
    expect(training.command).toEqual([
      "python", "-m", "vit_lab.train", "--profile", "smoke",
      "--output-dir", output, "--seed", "2", "--occlusion-augment",
    ]);
    const prediction = buildCommand({
      project: "vit",
      action: "predict",
      options: { model: "vit/model/best_model.pt", image: "uploads/test.png", occlusion: 30 },
    }, output);
    expect(prediction.command).toEqual([
      "python", "-m", "vit_lab.predict", "--checkpoint", resolve(RUNS_ROOT, "vit/model/best_model.pt"),
      "--occlusion", "0.3", "--output", resolve(output, "prediction.json"),
      resolve(RUNS_ROOT, "uploads/test.png"),
    ]);
  });

  test("拒绝未知操作", () => {
    expect(() => buildCommand({ project: "cnn", action: "shell", options: {} }, resolve(RUNS_ROOT, "cnn/test"))).toThrow("不支持");
  });

  test("拒绝越界文件路径", () => {
    expect(() => safeRunPath("../secret.txt")).toThrow("runs");
  });

  test("拒绝不支持的遮挡比例", () => {
    expect(() => buildCommand({
      project: "vit",
      action: "predict",
      options: { model: "vit/model.pt", image: "uploads/test.png", occlusion: 15 },
    }, resolve(RUNS_ROOT, "vit/test"))).toThrow("occlusion");
  });

  test("拒绝非图片上传", () => {
    expect(() => allowedUploadExtension("model.py")).toThrow("只允许");
  });
});
