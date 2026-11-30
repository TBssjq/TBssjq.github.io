const state = { jobs: [], selectedId: null, poll: null };

const element = (id) => document.getElementById(id);

function toast(message) {
  const node = element("toast");
  node.textContent = message;
  node.classList.add("is-visible");
  window.setTimeout(() => node.classList.remove("is-visible"), 3200);
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `请求失败：${response.status}`);
  return data;
}

function formObject(form) {
  const data = new FormData(form);
  const result = {};
  for (const [key, value] of data.entries()) {
    if (value instanceof File) continue;
    result[key] = value;
  }
  for (const input of form.querySelectorAll('input[type="checkbox"]')) {
    result[input.name] = input.checked;
  }
  return result;
}

function switchProject(project) {
  document.querySelectorAll(".project-tab").forEach((tab) => tab.classList.toggle("is-active", tab.dataset.project === project));
  for (const name of ["minigrid", "cnn", "vit"]) {
    element(`${name}-panel`).classList.toggle("is-hidden", name !== project);
  }
  history.replaceState(null, "", `/${project}`);
}

document.querySelectorAll(".project-tab").forEach((tab) => {
  tab.addEventListener("click", () => switchProject(tab.dataset.project));
});

for (const project of ["minigrid", "cnn", "vit"]) {
  element(`${project}-form`).addEventListener("submit", async (event) => {
    event.preventDefault();
    const options = formObject(event.currentTarget);
    options.seed = Number(options.seed);
    try {
      await request("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project, action: "train", options }),
      });
      toast("任务已提交，日志会持续更新。");
      await refreshJobs();
    } catch (error) {
      toast(error.message);
    }
  });
}

async function uploadImage(form) {
  const data = new FormData();
  data.append("image", form.elements.imageFile.files[0]);
  const response = await request("/api/upload", { method: "POST", body: data });
  return response.path;
}

for (const project of ["cnn", "vit"]) {
  element(`${project}-predict-form`).addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    try {
      const image = await uploadImage(form);
      const options = { model: form.elements.model.value.trim(), image };
      if (project === "vit") options.occlusion = Number(form.elements.occlusion.value);
      await request("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project, action: "predict", options }),
      });
      toast("预测任务已提交。");
      form.reset();
      await refreshJobs();
    } catch (error) {
      toast(error.message);
    }
  });
}

const statusText = { running: "运行中", succeeded: "已完成", failed: "失败", cancelled: "已终止" };

function renderJobs() {
  const list = element("job-list");
  if (!state.jobs.length) {
    list.innerHTML = '<p class="empty">还没有任务。提交一个短实验开始调试。</p>';
    return;
  }
  list.innerHTML = "";
  for (const job of state.jobs) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `job-row${job.id === state.selectedId ? " is-selected" : ""}`;
    const date = new Date(job.startedAt).toLocaleString("zh-CN");
    button.innerHTML = `<span><strong>${job.project} / ${job.action}</strong><small>${job.id} · ${date}</small></span><span class="status ${job.status}">${statusText[job.status]}</span><span>查看</span>`;
    button.addEventListener("click", () => selectJob(job.id));
    list.appendChild(button);
  }
}

async function refreshJobs() {
  const data = await request("/api/jobs");
  state.jobs = data.jobs;
  renderJobs();
  if (state.selectedId) await refreshDetail();
}

async function refreshDetail() {
  const data = await request(`/api/jobs/${state.selectedId}`);
  const job = data.job;
  element("job-detail").classList.remove("is-hidden");
  element("detail-title").textContent = `${job.project} / ${job.action} · ${job.id}`;
  element("job-log").textContent = job.log || "等待 Python 进程输出……";
  element("job-log").scrollTop = element("job-log").scrollHeight;
  element("cancel-job").disabled = job.status !== "running";
  await refreshFiles();
}

async function refreshFiles() {
  if (!state.selectedId) return;
  const data = await request(`/api/jobs/${state.selectedId}/files`);
  const list = element("file-list");
  list.innerHTML = "";
  if (!data.files.length) {
    list.innerHTML = '<p class="empty">任务结束后，这里会显示结果文件。</p>';
    return;
  }
  const job = state.jobs.find((item) => item.id === state.selectedId);
  const outputPath = job.outputDir.replaceAll("\\", "/").split("/runs/").at(-1);
  for (const file of data.files) {
    const encodedFile = file.path.split("/").map(encodeURIComponent).join("/");
    const link = document.createElement("a");
    link.className = "file-link";
    link.href = `/files/${outputPath}/${encodedFile}`;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.innerHTML = `<span>${file.path}</span><small>${(file.size / 1024).toFixed(1)} KB</small>`;
    list.appendChild(link);
  }
}

async function selectJob(id) {
  state.selectedId = id;
  renderJobs();
  await refreshDetail();
}

element("refresh-jobs").addEventListener("click", refreshJobs);
element("refresh-files").addEventListener("click", refreshFiles);
element("cancel-job").addEventListener("click", async () => {
  await request(`/api/jobs/${state.selectedId}/cancel`, { method: "POST" });
  toast("已发送终止信号。");
  await refreshJobs();
});

const initialProject = location.pathname.split("/").filter(Boolean).includes("vit") ? "vit"
  : location.pathname.split("/").filter(Boolean).includes("cnn") ? "cnn" : "minigrid";
switchProject(initialProject);
await refreshJobs();
state.poll = window.setInterval(refreshJobs, 1500);
