import { randomUUID } from "node:crypto";
import { resolve, sep, extname } from "node:path";
import { mkdir } from "node:fs/promises";

export const TUTORIAL_ROOT = resolve(import.meta.dir, "../../..");
export const PROJECTS_ROOT = resolve(TUTORIAL_ROOT, "projects");
export const RUNS_ROOT = resolve(TUTORIAL_ROOT, "runs");

export type ProjectName = "minigrid" | "cnn" | "vit";
export type JobStatus = "running" | "succeeded" | "failed" | "cancelled";

export interface JobRequest {
  project: ProjectName;
  action: string;
  options: Record<string, unknown>;
}

export interface Job {
  id: string;
  project: ProjectName;
  action: string;
  status: JobStatus;
  createdAt: string;
  startedAt: string;
  finishedAt: string | null;
  exitCode: number | null;
  command: string[];
  cwd: string;
  outputDir: string;
  log: string;
}

interface CommandDefinition {
  module: string;
  args: (options: Record<string, unknown>, outputDir: string) => string[];
}

const PROJECT_MODULES: Record<ProjectName, string> = {
  minigrid: "minigrid_lab",
  cnn: "cnn_lab",
  vit: "vit_lab",
};

function stringOption(options: Record<string, unknown>, key: string, allowed?: string[]): string {
  const value = options[key];
  if (typeof value !== "string" || !value) {
    throw new Error(`参数 ${key} 必须是非空字符串`);
  }
  if (allowed && !allowed.includes(value)) {
    throw new Error(`参数 ${key} 的值无效`);
  }
  return value;
}

function booleanOption(options: Record<string, unknown>, key: string): boolean {
  const value = options[key] ?? false;
  if (typeof value !== "boolean") {
    throw new Error(`参数 ${key} 必须是布尔值`);
  }
  return value;
}

function integerOption(options: Record<string, unknown>, key: string, min: number, max: number): number {
  const value = options[key];
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) {
    throw new Error(`参数 ${key} 必须是 ${min} 到 ${max} 之间的整数`);
  }
  return value;
}

function occlusionOption(options: Record<string, unknown>): number {
  const value = integerOption(options, "occlusion", 0, 30);
  if (![0, 10, 30].includes(value)) {
    throw new Error("参数 occlusion 必须为 0、10 或 30");
  }
  return value;
}

function profileOption(options: Record<string, unknown>): string {
  return stringOption(options, "profile", ["smoke", "full"]);
}

function runPath(value: string): string {
  const fullPath = resolve(RUNS_ROOT, value);
  if (fullPath !== RUNS_ROOT && !fullPath.startsWith(RUNS_ROOT + sep)) {
    throw new Error("文件路径必须位于 runs 目录内");
  }
  return fullPath;
}

const COMMANDS: Record<string, CommandDefinition> = {
  "minigrid.train": {
    module: "minigrid_lab.train",
    args: (options, outputDir) => {
      const args = ["--profile", profileOption(options), "--output", outputDir];
      if (booleanOption(options, "suite")) {
        args.push("--suite");
        return args;
      }
      args.push(
        "--algorithm", stringOption(options, "algorithm", ["PPO", "DQN"]),
        "--env", stringOption(options, "environment", ["empty", "doorkey"]),
        "--reward", stringOption(options, "reward", ["sparse", "step_penalty", "potential"]),
        "--seed", String(integerOption(options, "seed", 0, 1000000)),
      );
      return args;
    },
  },
  "cnn.train": {
    module: "cnn_lab.train",
    args: (options, outputDir) => {
      const args = [
        "--profile", profileOption(options),
        "--output", outputDir,
        "--seed", String(integerOption(options, "seed", 0, 1000000)),
      ];
      if (booleanOption(options, "augment")) args.push("--augment");
      if (booleanOption(options, "dropout")) args.push("--dropout");
      return args;
    },
  },
  "cnn.predict": {
    module: "cnn_lab.predict",
    args: (options, outputDir) => [
      "--checkpoint", runPath(stringOption(options, "model")),
      "--image", runPath(stringOption(options, "image")),
      "--output-dir", outputDir,
    ],
  },
  "vit.train": {
    module: "vit_lab.train",
    args: (options, outputDir) => {
      const args = [
        "--profile", profileOption(options),
        "--output-dir", outputDir,
        "--seed", String(integerOption(options, "seed", 0, 1000000)),
      ];
      if (booleanOption(options, "occlusionAugment")) args.push("--occlusion-augment");
      return args;
    },
  },
  "vit.predict": {
    module: "vit_lab.predict",
    args: (options, outputDir) => [
      "--checkpoint", runPath(stringOption(options, "model")),
      "--occlusion", String(occlusionOption(options) / 100),
      "--output", resolve(outputDir, "prediction.json"),
      runPath(stringOption(options, "image")),
    ],
  },
};

export function buildCommand(request: JobRequest, outputDir: string): { command: string[]; cwd: string } {
  if (!Object.hasOwn(PROJECT_MODULES, request.project)) {
    throw new Error("未知项目");
  }
  const key = `${request.project}.${request.action}`;
  const definition = COMMANDS[key];
  if (!definition) {
    throw new Error("该项目不支持此操作");
  }
  const python = process.env.PYTHON || "python";
  return {
    command: [python, "-m", definition.module, ...definition.args(request.options, outputDir)],
    cwd: resolve(PROJECTS_ROOT, request.project),
  };
}

async function readStream(stream: ReadableStream<Uint8Array>, append: (text: string) => void): Promise<void> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    append(decoder.decode(value, { stream: true }));
  }
  append(decoder.decode());
}

export class JobManager {
  private jobs = new Map<string, Job>();
  private processes = new Map<string, { kill: () => void }>();
  private maxConcurrent = 2;

  list(): Omit<Job, "log">[] {
    return [...this.jobs.values()]
      .sort((left, right) => right.startedAt.localeCompare(left.startedAt))
      .map(({ log: _log, ...job }) => job);
  }

  get(id: string): Job | undefined {
    return this.jobs.get(id);
  }

  runningCount(): number {
    return [...this.jobs.values()].filter((job) => job.status === "running").length;
  }

  async start(request: JobRequest): Promise<Job> {
    const id = `${Date.now()}-${randomUUID().slice(0, 8)}`;
    const outputDir = resolve(RUNS_ROOT, request.project, `web-${id}`);
    const { command, cwd } = buildCommand(request, outputDir);
    if (this.runningCount() >= this.maxConcurrent) {
      throw new Error("当前已有两个任务运行，请等待现有任务完成");
    }

    const job: Job = {
      id,
      project: request.project,
      action: request.action,
      status: "running",
      createdAt: new Date().toISOString(),
      startedAt: new Date().toISOString(),
      finishedAt: null,
      exitCode: null,
      command,
      cwd,
      outputDir,
      log: "",
    };
    this.jobs.set(id, job);
    await mkdir(outputDir, { recursive: true });
    await Bun.write(resolve(outputDir, "job.json"), JSON.stringify(job, null, 2));

    const processHandle = Bun.spawn({
      cmd: command,
      cwd,
      env: { ...process.env, PYTHONUNBUFFERED: "1" },
      stdout: "pipe",
      stderr: "pipe",
    });
    this.processes.set(id, processHandle);
    void this.finish(job, processHandle);
    return job;
  }

  private async finish(job: Job, processHandle: ReturnType<typeof Bun.spawn>): Promise<void> {
    const append = (text: string) => {
      job.log = (job.log + text).slice(-2_000_000);
    };
    const stdoutDone = readStream(processHandle.stdout, append);
    const stderrDone = readStream(processHandle.stderr, append);
    const exitCode = await processHandle.exited;
    await Promise.all([stdoutDone, stderrDone]);
    this.processes.delete(job.id);
    job.exitCode = exitCode;
    if (job.status !== "cancelled") {
      job.status = exitCode === 0 ? "succeeded" : "failed";
    }
    job.finishedAt = new Date().toISOString();
    await Bun.write(resolve(job.outputDir, "job.json"), JSON.stringify(job, null, 2));
  }

  cancel(id: string): boolean {
    const processHandle = this.processes.get(id);
    const job = this.jobs.get(id);
    if (!processHandle || !job || job.status !== "running") return false;
    processHandle.kill();
    job.status = "cancelled";
    job.finishedAt = new Date().toISOString();
    return true;
  }
}

export function safeRunPath(value: string): string {
  return runPath(value);
}

export function allowedUploadExtension(filename: string): string {
  const extension = extname(filename).toLowerCase();
  if (![".png", ".jpg", ".jpeg", ".webp"].includes(extension)) {
    throw new Error("只允许上传 PNG、JPG、JPEG 或 WebP 图片");
  }
  return extension;
}
