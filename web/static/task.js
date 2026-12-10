/* 一键处理作业：任务轮询 + 答案审核 */

const TASK = { id: null, timer: null, data: null };

function tabTitles() {
  return {
    home: "首页", courses: "课程", assignments: "作业", questions: "题目",
    task: "一键处理作业", analysis: "AI 分析", logs: "日志", settings: "设置",
  };
}

async function startTask() {
  try {
    const r = await api("/api/task/start", { method: "POST", body: JSON.stringify({ context: "", mode: (typeof CURRENT_MODE !== "undefined" ? CURRENT_MODE : "assist") }) });
    TASK.id = r.job_id;
    $("#checkMeta").textContent = "";
    pollTask();
    if (!TASK.timer) TASK.timer = setInterval(pollTask, 1500);
  } catch (e) {
    alert("启动失败：" + e.message);
  }
}

async function pollTask() {
  if (!TASK.id) return;
  try {
    const d = await api("/api/task/" + TASK.id);
    TASK.data = d;
    const total = d.total || 0;
    const finished = (d.done || 0) + (d.failed || 0);
    const pct = total ? Math.min(100, Math.round((finished / total) * 100)) : 0;
    $("#taskFill").style.width = pct + "%";
    const stageMap = {
      init: "初始化", analyze: "AI 分析中", verify: "二次复核", check: "格式自检",
      ready: "等待你审核",
    };
    $("#taskMeta").innerHTML = `
      <div class="k">任务</div><div class="v">${esc(d.id)}</div>
      <div class="k">状态</div><div class="v">${esc(d.status)} ${d.paused ? "（已暂停）" : ""}</div>
      <div class="k">阶段</div><div class="v">${esc(stageMap[d.stage] || d.stage || "-")}</div>
      <div class="k">进度</div><div class="v">${finished}/${total}（失败 ${d.failed || 0}）</div>
      ${d.error ? `<div class="k">错误</div><div class="v">${esc(d.error)}</div>` : ""}`;
    renderReview(d.items || []);
    if (d.status === "done" || d.status === "cancelled" || d.status === "failed") {
      clearInterval(TASK.timer); TASK.timer = null;
      loadTaskHistory();
      if (typeof refreshSummary === "function") refreshSummary();
    }
  } catch (e) {
    /* 轮询失败不打断界面 */
  }
}

function renderReview(items) {
  const box = $("#reviewList");
  if (!items.length) {
    box.innerHTML = '<div class="tiny">还没有任务。先在「题目」页提取题目，再点上面的「一键处理作业」。</div>';
    return;
  }
  box.innerHTML = items.map((it) => {
    const conf = Number(it.confidence || 0);
    const tagCls = it.needs_check ? "warn" : "ok";
    const statusMap = {
      pending: "待分析", done: "已分析", failed: "分析失败", confirmed: "已确认",
    };
    return `
    <div class="item" data-idx="${it.idx}">
      <div class="item-head">
        <div>
          <div class="item-title"><span class="qtype">${esc(it.qtype || "题目")}</span>第 ${it.idx} 题
            <span class="tag ${it.status === "confirmed" ? "ok" : (it.status === "failed" ? "err" : "")}">${statusMap[it.status] || it.status}</span>
          </div>
          <div class="item-sub">${esc(it.stem)}</div>
          ${(it.options || []).length ? `<div class="item-sub">${it.options.map((o) => esc(o.key) + ". " + esc(o.text)).join("　")}</div>` : ""}
        </div>
        <span class="tag ${tagCls}">置信度 ${(conf * 100).toFixed(0)}%</span>
      </div>
      <textarea data-answer="${it.idx}" placeholder="AI 建议答案（可修改）">${esc(it.answer || "")}</textarea>
      <div class="item-sub"><b>思路</b>：${esc(it.reasoning || "—")}</div>
      ${it.verify_note ? `<div class="item-sub"><b>复核/自检</b>：${esc(it.verify_note)}</div>` : ""}
      <div class="badge-row">
        <button class="btn small" data-save="${it.idx}">保存答案</button>
        <button class="btn small ghost" data-confirm="${it.idx}">确认这题</button>
        <button class="btn small ghost" data-copy="${it.idx}">复制答案</button>
        <button class="btn small ghost" data-locate="${it.idx}">页面定位</button>
        <button class="btn small ghost" data-retry="${it.idx}">重新分析</button>
        <button class="btn small ghost" data-mistake="${it.idx}">加入错题本</button>
        ${it.needs_check ? '<span class="tag warn">需人工检查</span>' : ""}
      </div>
    </div>`;
  }).join("");

  box.querySelectorAll("[data-save]").forEach((b) => {
    b.onclick = () => saveAnswer(Number(b.dataset.save), null);
  });
  box.querySelectorAll("[data-confirm]").forEach((b) => {
    b.onclick = () => saveAnswer(Number(b.dataset.confirm), "confirmed");
  });
  box.querySelectorAll("[data-copy]").forEach((b) => {
    b.onclick = () => copyOne(Number(b.dataset.copy), b);
  });
  box.querySelectorAll("[data-locate]").forEach((b) => {
    b.onclick = () => locateOne(Number(b.dataset.locate), b);
  });
  box.querySelectorAll("[data-mistake]").forEach((b) => {
    b.onclick = () => addMistake(Number(b.dataset.mistake), b);
  });
  box.querySelectorAll("[data-retry]").forEach((b) => {
    b.onclick = async () => {
      const idx = Number(b.dataset.retry);
      try {
        await api(`/api/task/${TASK.id}/retry`, { method: "POST", body: JSON.stringify({ index: idx }) });
        pollTask();
      } catch (e) { alert("重分析失败：" + e.message); }
    };
  });
}

async function saveAnswer(idx, status) {
  const ta = $(`#reviewList textarea[data-answer="${idx}"]`);
  const answer = ta ? ta.value : null;
  try {
    await api(`/api/task/${TASK.id}/item`, {
      method: "POST",
      body: JSON.stringify({ index: idx, answer, status }),
    });
    pollTask();
  } catch (e) { alert("保存失败：" + e.message); }
}

/* ---------- 智能复制 ---------- */
function setPasteHelper(title, text, tips) {
  const box = $("#pasteHelper");
  if (!box) return;
  box.innerHTML = `
    <div class="tiny">${esc(title)}</div>
    <pre class="out" style="margin-top:6px;max-height:120px">${esc(text || "（空）")}</pre>
    <div class="tiny">${esc(tips || "")}</div>`;
}

async function copyText(text, label) {
  try {
    await navigator.clipboard.writeText(text);
    setPasteHelper(label, text, "已复制到剪贴板。切到学习通页面，粘贴到对应题目即可，提交前请自己再核对一遍。");
    return true;
  } catch (e) {
    setPasteHelper(label, text, "浏览器拒绝写入剪贴板：请手动选中上面的文本复制。");
    return false;
  }
}

async function copyOne(idx, btn) {
  const ta = $(`#reviewList textarea[data-answer="${idx}"]`);
  const answer = (ta ? ta.value : "").trim();
  const item = (TASK.data?.items || []).find((i) => i.idx === idx) || {};
  try {
    const pre = await api(`/api/task/${TASK.id}/precheck?index=${idx}`);
    if (!pre.ok) {
      alert("先补全再复制：\n" + pre.blocking.join("\n"));
      return;
    }
    if (pre.warnings.length) {
      if (!confirm("这道题有以下提醒，仍要复制吗？\n\n" + pre.warnings.join("\n"))) return;
    }
  } catch (e) {
    alert("检查失败：" + e.message);
    return;
  }
  const qtype = item.qtype || "";
  const text = `第${idx}题（${qtype}）：${answer}`;
  if (await copyText(text, `第 ${idx} 题 · ${qtype}`) && btn) {
    btn.textContent = "已复制";
    setTimeout(() => (btn.textContent = "复制答案"), 1200);
  }
}

async function copyBatch(mode, qtype) {
  if (!TASK.id) return alert("还没有任务");
  try {
    const q = new URLSearchParams({ mode, format: "plain" });
    if (qtype) q.set("qtype", qtype);
    const r = await api(`/api/task/${TASK.id}/export?${q.toString()}`);
    if (!r.count) return alert("没有可复制的内容（可能还没答案，或没有已确认的题）");
    await copyText(r.text, `批量复制 · ${mode === "confirmed" ? "已确认" : (qtype || "全部")} · ${r.count} 题`);
    $("#copyMeta").textContent = `已复制 ${r.count} 题${r.skipped ? `，跳过 ${r.skipped} 题（无答案）` : ""}`;
  } catch (e) {
    alert("复制失败：" + e.message);
  }
}

/* ---------- 页面定位（只高亮）---------- */
async function locateOne(idx, btn) {
  try {
    const r = await api("/api/locate", {
      method: "POST", body: JSON.stringify({ index: idx, job_id: TASK.id || "" }),
    });
    if (!r.found) return alert("没能在页面上定位到这道题：" + (r.reason || "未知原因"));
    if (btn) { btn.textContent = "已定位"; setTimeout(() => (btn.textContent = "页面定位"), 1500); }
  } catch (e) {
    alert("定位失败：" + e.message);
  }
}

/* ---------- 错题本 ---------- */
async function addMistake(idx) {
  const ta = $(`#reviewList textarea[data-answer="${idx}"]`);
  const my = prompt("这题你实际答的是什么？（可留空）", ta ? ta.value : "");
  try {
    await api("/api/mistakes", {
      method: "POST",
      body: JSON.stringify({ job_id: TASK.id, index: idx, my_answer: my || "", note: "" }),
    });
    if (typeof loadMistakes === "function") loadMistakes();
    alert(`第 ${idx} 题已加入错题本`);
  } catch (e) {
    alert("加入失败：" + e.message);
  }
}

async function loadTaskHistory() {
  try {
    const r = await api("/api/task/history?limit=10");
    const box = $("#historyJobs");
    if (!r.items || !r.items.length) { box.innerHTML = '<div class="tiny">暂无历史任务</div>'; return; }
    box.innerHTML = r.items.map((j) => `
      <div class="item">
        <div class="item-head">
          <div>
            <div class="item-title">${esc(j.id)}</div>
            <div class="item-sub">${esc(j.status)} · ${esc(j.stage || "")} · 完成 ${j.done}/${j.total} · 失败 ${j.failed}</div>
          </div>
          <button class="btn small ghost" data-load="${esc(j.id)}">查看</button>
        </div>
      </div>`).join("");
    box.querySelectorAll("[data-load]").forEach((b) => {
      b.onclick = () => { TASK.id = b.dataset.load; pollTask(); };
    });
  } catch (e) { /* ignore */ }
}

document.addEventListener("DOMContentLoaded", () => {
  const bStart = $("#btnTaskStart");
  if (!bStart) return;
  bStart.onclick = startTask;
  $("#btnTaskPause").onclick = async () => {
    if (!TASK.id) return alert("还没有运行中的任务");
    await api(`/api/task/${TASK.id}/pause`, { method: "POST" });
    pollTask();
  };
  $("#btnTaskResume").onclick = async () => {
    if (!TASK.id) return alert("还没有任务");
    await api(`/api/task/${TASK.id}/resume`, { method: "POST" });
    if (!TASK.timer) TASK.timer = setInterval(pollTask, 1500);
    pollTask();
  };
  $("#btnTaskCancel").onclick = async () => {
    if (!TASK.id) return;
    if (!confirm("确定取消当前任务？已分析的结果会保留。")) return;
    await api(`/api/task/${TASK.id}/cancel`, { method: "POST" });
    pollTask();
  };
  $("#btnConfirmAll").onclick = async () => {
    if (!TASK.id) return alert("还没有任务");
    const r = await api(`/api/task/${TASK.id}/confirm_all`, { method: "POST" });
    alert(`已确认 ${r.confirmed} 题`);
    pollTask();
  };
  $("#btnCheckAll").onclick = async () => {
    if (!TASK.id) return alert("还没有任务");
    const r = await api("/api/answer_check?job_id=" + TASK.id);
    $("#checkMeta").textContent = `自检：${r.total} 题，${r.issues} 题有问题`;
  };
  const bAll = $("#btnCopyAll");
  if (bAll) {
    bAll.onclick = () => copyBatch("all");
    $("#btnCopyConfirmed").onclick = () => copyBatch("confirmed");
    $("#btnCopyType").onclick = () => {
      const t = $("#copyType").value;
      if (!t) return alert("请先选择题型");
      copyBatch("bytype", t);
    };
  }

  /* 一键处理整份作业 */
  const bQuick = $("#btnQuick");
  if (bQuick) {
    bQuick.onclick = async () => {
      if (!confirm("将在当前打开的作业页上执行：读取题目 → AI 分析 → 二次核验 → 整理答案。\n不会填写、不会提交。继续？")) return;
      bQuick.disabled = true;
      bQuick.textContent = "处理中…";
      try {
        const r = await api("/api/task/quick", {
          method: "POST",
          body: JSON.stringify({ mode: (typeof CURRENT_MODE !== "undefined" ? CURRENT_MODE : "assist") }),
        });
        TASK.id = r.job_id;
        if (!TASK.timer) TASK.timer = setInterval(pollTask, 1500);
        pollTask();
        if (typeof switchTab === "function") switchTab("task");
      } catch (e) {
        alert("一键处理失败：" + e.message);
      }
      bQuick.disabled = false;
      bQuick.textContent = "一键处理整份作业";
    };
  }

  /* 答案总表 */
  const bPrev = $("#btnReportPreview");
  if (bPrev) {
    bPrev.onclick = async () => {
      if (!TASK.id) return alert("还没有任务");
      try {
        const r = await api(`/api/task/${TASK.id}/report_preview?detail=false`);
        $("#reportBox").textContent = r.text;
      } catch (e) { alert("生成失败：" + e.message); }
    };
    const dl = (fmt, detail) => {
      if (!TASK.id) return alert("还没有任务");
      const q = new URLSearchParams({ format: fmt, detail: String(detail) });
      window.open(`/api/task/${TASK.id}/report?${q.toString()}`, "_blank");
    };
    $("#btnExportTxt").onclick = () => dl("txt", false);
    $("#btnExportMd").onclick = () => dl("md", true);
    $("#btnExportCsv").onclick = () => dl("csv", false);
  }

  loadTaskHistory();
});

/* 任务完成后刷新题型下拉与状态摘要 */
async function refreshSummary() {
  if (!TASK.id) return;
  try {
    const s = await api(`/api/task/${TASK.id}/summary`);
    const sel = $("#copyType");
    if (sel && s.types) {
      sel.innerHTML = '<option value="">按题型复制…</option>' +
        s.types.filter((t) => t.has_answer).map((t) => `<option value="${esc(t.type)}">${esc(t.type)}（${t.has_answer}）</option>`).join("");
    }
    $("#copyMeta").textContent = `共 ${s.total} 题 · 有答案 ${s.with_answer} · 已确认 ${s.confirmed}` +
      (s.conflicts.length ? ` · 冲突题 ${s.conflicts.join(",")}` : "");
  } catch (e) { /* ignore */ }
}
