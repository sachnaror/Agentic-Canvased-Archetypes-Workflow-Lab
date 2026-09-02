let currentRunId = null;
let selectedStageId = null;
let latestRun = null;
let pollHandle = null;

const statusGlyph = {
  queued: "...",
  running: ">>",
  completed: "OK",
  failed: "!!",
  blocked: "!!",
  waiting_for_approval: "H",
  skipped: "-",
  rejected: "NO"
};

async function startWorkflow(simulateFailure = false) {
  const response = await fetch("/api/workflows", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({simulate_test_failure: simulateFailure})
  });
  latestRun = await response.json();
  currentRunId = latestRun.id;
  selectedStageId = latestRun.tasks[0]?.stage_id;
  render(latestRun);
  if (pollHandle) clearInterval(pollHandle);
  pollHandle = setInterval(loadCurrentRun, 1200);
}

async function loadCurrentRun() {
  if (!currentRunId) return;
  const response = await fetch(`/api/workflows/${currentRunId}`);
  latestRun = await response.json();
  render(latestRun);
  if (["completed", "blocked", "failed", "rejected"].includes(latestRun.status)) {
    clearInterval(pollHandle);
  }
}

async function approve(approved) {
  const comment = document.getElementById("approvalComment").value;
  const response = await fetch(`/api/workflows/${currentRunId}/approve`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({approved, actor: "demo-user", comment})
  });
  latestRun = await response.json();
  render(latestRun);
}

function render(run) {
  document.getElementById("runStatus").textContent = readable(run.status);
  const current = run.tasks.find(task => task.stage_id === run.current_stage_id);
  if (run.status === "waiting_for_approval") {
    selectedStageId = "human_approval";
  }
  document.getElementById("currentStage").textContent = current?.name || "-";
  const completed = run.tasks.filter(task => task.status === "completed").length;
  const progress = Math.round((completed / run.tasks.length) * 100);
  document.getElementById("progressLabel").textContent = `${progress}%`;
  document.getElementById("progressBar").style.width = `${progress}%`;
  const before = run.summary.initial_vulnerability_count;
  const after = run.summary.new_vulnerability_count;
  document.getElementById("vulnCounts").textContent = before === undefined ? "-" : `${before} -> ${after ?? "pending"}`;

  const stages = document.getElementById("stages");
  stages.innerHTML = "";
  run.tasks.forEach(task => {
    const item = document.createElement("article");
    item.className = `stage ${task.stage_id === selectedStageId ? "active" : ""}`;
    item.onclick = () => {
      selectedStageId = task.stage_id;
      render(run);
    };
    item.innerHTML = `
      <div class="node ${task.status}">${statusGlyph[task.status] || "?"}</div>
      <div><strong>${task.name}</strong><br /><small>${task.agent}</small></div>
      <span class="stageStatus ${task.status}">${readable(task.status)}</span>
    `;
    stages.appendChild(item);
  });

  renderDetails(run);
}

function renderDetails(run) {
  const task = run.tasks.find(item => item.stage_id === selectedStageId) || run.tasks[0];
  if (!task) return;
  document.getElementById("detailsEmpty").hidden = true;
  document.getElementById("details").hidden = false;
  document.getElementById("detailAgent").textContent = task.agent;
  document.getElementById("detailName").textContent = task.name;
  document.getElementById("detailStatus").textContent = readable(task.status);
  document.getElementById("detailStatus").className = `pill ${task.status}`;
  document.getElementById("detailDescription").textContent = task.description;

  const rows = {
    "Started": task.started_at || "-",
    "Ended": task.ended_at || "-",
    "Command": task.command || task.metadata.command || "-",
    "Error": task.error || "-",
    "Files Changed": listOrDash(task.metadata.changed_files || run.summary.changed_files),
    "Dependencies": formatJson(task.metadata.dependency_changes || task.metadata.recommendations),
    "Vulnerabilities": formatJson(task.metadata.vulnerabilities || task.metadata.classified_findings),
    "Test Result": formatJson(task.metadata.passed === undefined ? run.summary.test_result : task.metadata),
    "PR": formatJson(task.metadata.url ? task.metadata : run.summary.pull_request)
  };
  const meta = document.getElementById("detailMeta");
  meta.innerHTML = Object.entries(rows)
    .filter(([, value]) => value !== undefined && value !== "")
    .map(([key, value]) => `<dt>${key}</dt><dd>${value}</dd>`)
    .join("");

  const events = run.events.filter(event => !event.task_id || event.task_id === task.id);
  document.getElementById("eventList").innerHTML = events.map(event => `
    <li><time>${event.created_at}</time><strong>${readable(event.event_type)}</strong><br />${event.message}</li>
  `).join("");

  const approvalBox = document.getElementById("approvalBox");
  approvalBox.hidden = !(run.status === "waiting_for_approval" && task.stage_id === "human_approval");
}

function readable(value) {
  return String(value || "").replaceAll("_", " ");
}

function listOrDash(value) {
  return Array.isArray(value) && value.length ? value.join(", ") : "-";
}

function formatJson(value) {
  if (!value) return "-";
  return `<pre>${escapeHtml(JSON.stringify(value, null, 2))}</pre>`;
}

function escapeHtml(value) {
  return value.replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  }[char]));
}

document.getElementById("startBtn").onclick = () => startWorkflow(false);
document.getElementById("failBtn").onclick = () => startWorkflow(true);
document.getElementById("approveBtn").onclick = () => approve(true);
document.getElementById("rejectBtn").onclick = () => approve(false);

fetch("/api/workflows")
  .then(response => response.json())
  .then(runs => {
    if (runs.length) {
      latestRun = runs[0];
      currentRunId = latestRun.id;
      selectedStageId = latestRun.current_stage_id || latestRun.tasks[0]?.stage_id;
      render(latestRun);
      pollHandle = setInterval(loadCurrentRun, 2000);
    }
  });
