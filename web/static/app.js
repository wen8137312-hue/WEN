/* StudyMate 前端逻辑：纯原生 JS，无构建步骤 */
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));

const state = {
  tab: "home",
  questions: [],
  analysis: null,
};

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = { raw: text }; }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || res.statusText;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* ---------- 标签切换 ---------- */
function switchTab(name) {
  state.tab = name;
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
  const titles = {
    home: "首页", courses: "课程", assignments: "作业", questions: "题目",
    task: "一键处理作业", analysis: "AI 分析", logs: "日志", settings: "设置",
  };
  $("#pageTitle").textContent = titles[name] || "首页";
  if (name === "logs") loadLogs();
  if (name === "questions") renderQuestions();
  if (name === "analysis") renderAnalysis();
  if (name === "settings") loadSettings();
  if (name === "task") {
    if (typeof loadTaskHistory === "function") loadTaskHistory();
    if (typeof TASK !== "undefined" && TASK.id && typeof pollTask === "function") pollTask();
  }
}

$$(".nav-item").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));

/* ---------- 状态 ---------- */
async function refreshStatus() {
  try {
    const s = await api("/api/status");
    const e = s.edge || {};
    const box = $("#statusBox");
    box.innerHTML = `
      <div class="k">Edge 安装</div><div class="v">${e.edge_found ? "已安装" : "未检测到"}</div>
      <div class="k">Edge 进程</div><div class="v">${e.edge_running ? "运行中" : "未运行"}</div>
      <div class="k">调试端口</div><div class="v">${e.cdp_port} · ${e.cdp_open ? "已开放" : "未开放"}</div>
      <div class="k">浏览器版本</div><div class="v">${esc(e.browser_version || "—")}</div>
      <div class="k">面板连接</div><div class="v">${s.browser_connected ? "已连接" : "未连接"}</div>
      <div class="k">当前页面</div><div class="v">${esc((s.page && (s.page.title || s.page.url)) || "—")}</div>
      <div class="k">题目缓存</div><div class="v">${s.questions_loaded} 道</div>
      <div class="k">模型</div><div class="v">${esc((s.settings && s.settings.ai_model) || "—")} ${s.settings && s.settings.has_api_key ? "（Key 已配置）" : "（未配置 Key）"}</div>`;
    $("#tipsBox").innerHTML = (e.tips || []).map((t) => `<div class="tip">${esc(t)}</div>`).join("");
    const pill = $("#sideStatus");
    pill.textContent = s.browser_connected ? "已连接浏览器" : (e.cdp_open ? "端口已开，待连接" : "未连接");
    pill.className = "pill " + (s.browser_connected ? "pill-ok" : (e.cdp_open ? "pill-warn" : "pill-gray"));
    if (s.page) {
      $("#pageUrl").textContent = s.page.url || "";
      $("#pageTitle").textContent = titlesOf(state.tab);
    }
  } catch (e) {
    $("#statusBox").innerHTML = `<div class="k">错误</div><div class="v">${esc(e.message)}</div>`;
  }
}

function titlesOf(tab) {
  const m = {
    home: "首页", courses: "课程", assignments: "作业", questions: "题目",
    analysis: "AI 分析", logs: "日志", settings: "设置",
  };
  return m[tab] || "首页";
}

/* ---------- 动作 ---------- */
$("#btnLaunch").onclick = async () => {
  try {
    const r = await api("/api/browser/launch", { method: "POST" });
    alert(r.already ? "调试端口已在运行" : "已启动调试浏览器（新窗口，需要你手动登录）");
    refreshStatus();
  } catch (e) { alert("启动失败：" + e.message); }
};

$("#btnConnect").onclick = async () => {
  try {
    const r = await api("/api/browser/connect", { method: "POST" });
    alert("已连接：" + (r.title || r.url));
    refreshStatus(); loadShot();
  } catch (e) { alert("连接失败：" + e.message); }
};

$("#btnRefresh").onclick = () => { refreshStatus(); if (state.tab === "logs") loadLogs(); };
$("#btnShot").onclick = loadShot;

async function loadShot() {
  const img = $("#shot");
  img.src = "/api/screenshot?ts=" + Date.now();
  img.onerror = () => { img.removeAttribute("src"); };
  try {
    const st = await api("/api/status");
  } catch (e) { /* ignore */ }
}

$("#btnGoto").onclick = async () => {
  const url = $("#gotoUrl").value.trim();
  if (!url) return;
  try {
    await api("/api/action", { method: "POST", body: JSON.stringify({ type: "goto", url }) });
    $("#quickOut").textContent = "已跳转：" + url;
    refreshStatus(); loadShot();
  } catch (e) { $("#quickOut").textContent = "失败：" + e.message; }
};

/* 学习通快捷 */
$("#btnCxState").onclick = async () => {
  try {
    const r = await api("/api/chaoxing/state");
    $("#quickOut").textContent = JSON.stringify(r, null, 2);
  } catch (e) { $("#quickOut").textContent = "失败：" + e.message; }
};

$("#btnCxCourses").onclick = async () => {
  $("#quickOut").textContent = "抓取中…";
  try {
    const r = await api("/api/chaoxing/courses");
    $("#quickOut").textContent = `解析到 ${r.count} 门课程`;
    renderCourses(r.courses);
    switchTab("courses");
  } catch (e) { $("#quickOut").textContent = "失败：" + e.message; }
};

$("#btnCxAssignments").onclick = async () => {
  $("#quickOut").textContent = "抓取中…";
  try {
    const r = await api("/api/chaoxing/assignments");
    $("#quickOut").textContent = `解析到 ${r.count} 条作业`;
    renderAssignments(r.items);
    switchTab("assignments");
  } catch (e) { $("#quickOut").textContent = "失败：" + e.message; }
};

$("#btnCxExtract").onclick = extractQuestions;
$("#btnExtract2").onclick = extractQuestions;

async function extractQuestions() {
  try {
    const r = await api("/api/chaoxing/extract", { method: "POST" });
    state.questions = (r.payload && r.payload.questions) || [];
    $("#quickOut").textContent = `提取 ${r.count} 道题，已保存：${r.json_path}`;
    renderQuestions();
    switchTab("questions");
  } catch (e) { alert("提取失败：" + e.message); }
}

/* ---------- 渲染 ---------- */
function renderCourses(list) {
  const box = $("#courseList");
  if (!list || !list.length) { box.innerHTML = '<div class="tiny">没有解析到课程。请确认已登录并停在课程页。</div>'; return; }
  box.innerHTML = list.map((c) => `
    <div class="item">
      <div class="item-head">
        <div>
          <div class="item-title">${esc(c.title)}</div>
          <div class="item-sub">${esc(c.href || "")}</div>
        </div>
        <button class="btn small ghost" data-open="${esc(c.href || "")}">打开</button>
      </div>
    </div>`).join("");
  box.querySelectorAll("[data-open]").forEach((b) => {
    b.onclick = async () => {
      const href = b.dataset.open;
      if (!href) return;
      try {
        await api("/api/action", { method: "POST", body: JSON.stringify({ type: "goto", url: href }) });
        loadShot();
      } catch (e) { alert(e.message); }
    };
  });
}

function renderAssignments(items) {
  const tb = $("#assignTable tbody");
  if (!items || !items.length) {
    tb.innerHTML = '<tr><td colspan="4" class="tiny">没有解析到作业。请打开作业列表页后重试。</td></tr>';
    return;
  }
  tb.innerHTML = items.map((a, i) => `
    <tr>
      <td>${esc(a.title)}</td>
      <td><span class="tag ${/已完成|已交|已批阅/.test(a.status) ? "ok" : (/未交|待做|未开始/.test(a.status) ? "warn" : "")}">${esc(a.status || "—")}</span></td>
      <td>${esc(a.due || "—")}</td>
      <td><button class="btn small ghost" data-href="${esc(a.href || "")}">打开</button></td>
    </tr>`).join("");
  tb.querySelectorAll("[data-href]").forEach((b) => {
    b.onclick = async () => {
      const href = b.dataset.href;
      if (!href) return alert("这条没有链接，请在浏览器里手动点开");
      try {
        await api("/api/chaoxing/open", { method: "POST", body: JSON.stringify({ href }) });
        loadShot();
      } catch (e) { alert(e.message); }
    };
  });
}

function renderQuestions() {
  const box = $("#questionList");
  const qs = state.questions.length ? state.questions : [];
  if (!qs.length) {
    box.innerHTML = '<div class="tiny">还没有题目。请打开作业详情页，点右上角“从当前页提取”。</div>';
    return;
  }
  box.innerHTML = qs.map((q) => `
    <div class="item">
      <div class="item-head">
        <div>
          <div class="item-title"><span class="qtype">${esc(q.type || "题目")}</span>第 ${q.index} 题</div>
          <div class="item-sub">${esc(q.stem)}</div>
        </div>
      </div>
      ${(q.options || []).length ? `<div class="item-sub">${q.options.map((o) => `${esc(o.key)}. ${esc(o.text)}`).join("　")}</div>` : ""}
    </div>`).join("");
}

function renderAnalysis() {
  const a = state.analysis;
  const box = $("#analysisList");
  if (!a) { box.innerHTML = '<div class="tiny">还没有分析结果。先在“题目”页点“交给 AI 分析”。</div>'; return; }
  $("#disclaimer").textContent = a.disclaimer || "";
  $("#analysisMeta").textContent = `模型 ${a.model}｜${a.count} 题｜需复核 ${a.uncertain} 题`;
  box.innerHTML = a.items.map((it) => {
    const cls = it.confidence >= 0.75 ? "high" : (it.confidence >= 0.5 ? "mid" : "low");
    return `
    <div class="item">
      <div class="item-head">
        <div>
          <div class="item-title"><span class="qtype">${esc(it.type || "题目")}</span>第 ${it.index} 题</div>
          <div class="item-sub">${esc(it.stem)}</div>
        </div>
        <span class="tag ${it.needs_check ? "warn" : "ok"}">置信度 ${(it.confidence * 100).toFixed(0)}%</span>
      </div>
      <div class="item-sub"><b>考点</b>：${esc(it.topic || "—")}</div>
      <div class="item-sub"><b>思路</b>：${esc(it.reasoning || "—")}</div>
      <div class="item-sub"><b>参考</b>：${esc(it.suggestion || "—")}</div>
      ${it.note ? `<div class="item-sub"><b>提醒</b>：${esc(it.note)}</div>` : ""}
    </div>`;
  }).join("");
}

$("#btnAnalyze").onclick = async () => {
  const btn = $("#btnAnalyze");
  btn.disabled = true; btn.textContent = "分析中…";
  try {
    const r = await api("/api/ai/analyze", { method: "POST", body: JSON.stringify({ context: "" }) });
    state.analysis = r;
    renderAnalysis();
    switchTab("analysis");
  } catch (e) { alert("分析失败：" + e.message); }
  btn.disabled = false; btn.textContent = "交给 AI 分析";
};

$("#btnLoadCourses").onclick = async () => {
  try { const r = await api("/api/chaoxing/courses"); renderCourses(r.courses); } catch (e) { alert(e.message); }
};

$("#btnLoadAssignments").onclick = async () => {
  const url = $("#assignUrl").value.trim();
  try {
    const r = await api("/api/chaoxing/assignments" + (url ? "?url=" + encodeURIComponent(url) : ""));
    renderAssignments(r.items);
  } catch (e) { alert(e.message); }
};

$("#btnLoadLogs").onclick = loadLogs;

/* 导出与历史 */
$("#btnExportQ").onclick = () => { window.open("/api/export?kind=questions", "_blank"); };
$("#btnExportA").onclick = () => { window.open("/api/export?kind=analysis", "_blank"); };
$("#btnHistory").onclick = async () => {
  const box = $("#historyBox");
  try {
    const r = await api("/api/history?limit=20");
    if (!r.items || !r.items.length) { box.innerHTML = '<div class="tiny">暂无历史记录</div>'; return; }
    box.innerHTML = r.items.map((x) => {
      const t = new Date(x.created_at * 1000).toLocaleString();
      return `<div class="item"><div class="item-head"><div>
        <div class="item-title">${esc(t)} · ${esc(x.model || "")}</div>
        <div class="item-sub">置信度 ${(x.confidence * 100).toFixed(0)}% · ${esc((x.suggestion || "").slice(0, 80))}</div>
      </div></div></div>`;
    }).join("");
  } catch (e) { box.innerHTML = `<div class="tiny">读取失败：${esc(e.message)}</div>`; }
};

async function loadLogs() {
  try {
    const r = await api("/api/logs");
    const lines = (r.items || []).map((x) => {
      const t = new Date(x.created_at * 1000).toLocaleTimeString();
      return `[${t}] ${x.level.toUpperCase()} ${x.message}`;
    });
    const adapter = (r.adapter || []).map((x) => "ADAPTER " + x);
    $("#logBox").textContent = [...lines.reverse(), "", "— 适配器调试 —", ...adapter].join("\n") || "暂无日志";
  } catch (e) { $("#logBox").textContent = "读取失败：" + e.message; }
}

/* ---------- 设置 ---------- */
async function loadSettings() {
  try {
    const s = await api("/api/settings");
    $("#setBaseUrl").value = s.ai_base_url || "";
    $("#setModel").value = s.ai_model || "";
    $("#setKey").value = "";
    $("#setTemp").value = s.ai_temperature;
    $("#setCdp").value = s.cdp_url || "";
    $("#setStart").value = s.start_url || "";
    $("#setProfile").value = s.edge_user_data_dir || "";
  } catch (e) { /* ignore */ }
}

$("#btnSaveSettings").onclick = async () => {
  const body = {
    ai_base_url: $("#setBaseUrl").value.trim() || undefined,
    ai_model: $("#setModel").value.trim() || undefined,
    ai_api_key: $("#setKey").value.trim() || undefined,
    ai_temperature: parseFloat($("#setTemp").value || "0.2"),
    cdp_url: $("#setCdp").value.trim() || undefined,
    start_url: $("#setStart").value.trim() || undefined,
    edge_user_data_dir: $("#setProfile").value.trim() || undefined,
  };
  try {
    await api("/api/settings", { method: "POST", body: JSON.stringify(body) });
    $("#saveMsg").textContent = "已保存（Key 不会写入磁盘，除非你填写且没有环境变量）";
    refreshStatus();
  } catch (e) { $("#saveMsg").textContent = "保存失败：" + e.message; }
};

/* ---------- 初始化 ---------- */
(async function init() {
  await refreshStatus();
  loadShot();
  setInterval(refreshStatus, 8000);
})();
