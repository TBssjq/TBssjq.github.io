import { randomUUID } from "node:crypto";
import { resolve, sep, extname } from "node:path";
import { mkdir } from "node:fs/promises";
import { JobManager, RUNS_ROOT, TUTORIAL_ROOT, allowedUploadExtension, safeRunPath } from "./jobs";

const manager = new JobManager();
const publicDir = resolve(import.meta.dir, "../public");
const maxUploadBytes = 10 * 1024 * 1024;

const mimeTypes: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".csv": "text/csv; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".md": "text/markdown; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".mp4": "video/mp4",
};

function json(data: unknown, status = 200): Response {
  return Response.json(data, { status });
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "请求处理失败";
}

function validateRequest(value: unknown) {
  if (!value || typeof value !== "object") throw new Error("请求正文必须是 JSON 对象");
  const request = value as { project?: unknown; action?: unknown; options?: unknown };
  if (typeof request.project !== "string" || typeof request.action !== "string") {
    throw new Error("缺少项目或操作名称");
  }
  if (!request.options || typeof request.options !== "object" || Array.isArray(request.options)) {
    throw new Error("options 必须是对象");
  }
  return request as { project: "minigrid" | "cnn" | "vit"; action: string; options: Record<string, unknown> };
}

async function listFiles(directory: string, base = directory): Promise<unknown[]> {
  const files: unknown[] = [];
  for await (const entry of new Bun.Glob("**/*").scan({ cwd: directory, onlyFiles: true })) {
    const fullPath = resolve(directory, entry);
    const file = Bun.file(fullPath);
    const relativePath = fullPath.slice(base.length + 1).replaceAll("\\", "/");
    files.push({ path: relativePath, size: file.size, extension: extname(entry).toLowerCase() });
    if (files.length >= 2000) break;
  }
  return files.sort((left, right) => String((left as { path: string }).path).localeCompare(String((right as { path: string }).path)));
}

Bun.serve({
  hostname: process.env.HOST || "127.0.0.1",
  port: Number(process.env.PORT || 4173),
  async fetch(request) {
    const url = new URL(request.url);
    const pathname = decodeURIComponent(url.pathname);

    if (pathname === "/api/health" && request.method === "GET") {
      return json({ status: "ok", projects: ["minigrid", "cnn", "vit"] });
    }

    if (pathname === "/api/jobs" && request.method === "GET") {
      return json({ jobs: manager.list() });
    }

    if (pathname === "/api/jobs" && request.method === "POST") {
      const contentLength = Number(request.headers.get("content-length") || 0);
      if (contentLength > 64 * 1024) return json({ error: "请求正文过大" }, 413);
      const body = validateRequest(await request.json());
      const job = await manager.start(body);
      return json({ job: { ...job, log: undefined } }, 202);
    }

    const jobMatch = pathname.match(/^\/api\/jobs\/([A-Za-z0-9-]+)(\/(logs|files|cancel))?$/);
    if (jobMatch && request.method === "GET") {
      const job = manager.get(jobMatch[1]);
      if (!job) return json({ error: "任务不存在" }, 404);
      if (jobMatch[3] === "logs") return new Response(job.log, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
      if (jobMatch[3] === "files") return json({ files: await listFiles(job.outputDir) });
      return json({ job: { ...job, log: job.log.slice(-50000) } });
    }

    if (jobMatch && jobMatch[3] === "cancel" && request.method === "POST") {
      const cancelled = manager.cancel(jobMatch[1]);
      return json({ cancelled }, cancelled ? 200 : 409);
    }

    if (pathname === "/api/upload" && request.method === "POST") {
      const contentLength = Number(request.headers.get("content-length") || 0);
      if (contentLength > maxUploadBytes) return json({ error: "图片不能超过 10 MB" }, 413);
      const form = await request.formData();
      const file = form.get("image");
      if (!(file instanceof File)) return json({ error: "请选择图片" }, 400);
      const extension = allowedUploadExtension(file.name);
      if (file.size > maxUploadBytes) return json({ error: "图片不能超过 10 MB" }, 413);
      const relativePath = `uploads/${randomUUID()}${extension}`;
      const fullPath = safeRunPath(relativePath);
      await mkdir(resolve(RUNS_ROOT, "uploads"), { recursive: true });
      await Bun.write(fullPath, file);
      return json({ path: relativePath }, 201);
    }

    if (pathname.startsWith("/files/")) {
      const relativePath = pathname.slice("/files/".length);
      const fullPath = safeRunPath(relativePath);
      const file = Bun.file(fullPath);
      if (!(await file.exists())) return json({ error: "文件不存在" }, 404);
      return new Response(file, {
        headers: { "Content-Type": mimeTypes[extname(fullPath).toLowerCase()] || "application/octet-stream" },
      });
    }

    if (request.method !== "GET") return json({ error: "请求方法无效" }, 405);
    if (["/", "/minigrid", "/cnn", "/vit"].includes(pathname)) {
      return new Response(Bun.file(resolve(publicDir, "index.html")));
    }
    const staticPath = resolve(publicDir, `.${pathname}`);
    if (staticPath.startsWith(publicDir + sep)) {
      const file = Bun.file(staticPath);
      if (await file.exists()) {
        return new Response(file, {
          headers: { "Content-Type": mimeTypes[extname(staticPath).toLowerCase()] || "application/octet-stream" },
        });
      }
    }
    return new Response("页面不存在", { status: 404 });
  },
});

console.log(`AI 项目调试台: http://127.0.0.1:${process.env.PORT || 4173}`);
console.log(`教程目录: ${TUTORIAL_ROOT}`);
