/* 双模式：入口卡片、模式横幅、练习题自动填写 */

let CURRENT_MODE = "assist";

function modeLabel(m) {
  return m === "practice" ? "练习题全自动" : "正式作业辅助";
}

function updateModeBanner(info) {
  const box = $("#modeBanner");
  if (!box) return;
  const practice = CURRENT_MODE === "practice";
  const gate = (info && info.gate) || {};
  if (!practice) {
    box.className = "modebanner";
    box.innerHTML = "<b>当前模式：正式作业辅助</b> —— 只做读取、分析、核验、复制、定位；" +
      "<b>不会</b>自动填写或提交答案。";
  } else {
    box.className = "modebanner warn";
    const ok = gate.ok;
    box.innerHTML = "<b>当前模式：练习题全自动</b> —— 自动填写与核对只在白名单/本机页面生效。" +
      `<br>目标页面：${esc((info && info.current_url) || "（未连接）")}` +
      `<br>闸门判定：<b>${ok ? "允许" : "禁止"}</b> —— ${esc(gate.reason || "")}`;
  }
  const bar = $("#practiceBar");
  if (bar) bar.style.display = practice ? "flex" : "none";
}

async function refreshMode() {
  try {
    const info = await api("/api/mode");
    updateModeBanner(info);
    return info;
  } catch (e) {
    updateModeBanner({});
    return null;
  }
}

function setMode(mode) {
  CURRENT_MODE = mode;
  $$(".modecard").forEach((c) => c.classList.toggle("active", c.dataset.mode === mode));
  const target = mode === "practice" ? "task" : "task";
  if (typeof switchTab === "function") switchTab(target);
  refreshMode();
}

document.addEventListener("DOMContentLoaded", () => {
  $$(".modecard").forEach((c) => {
    c.onclick = () => setMode(c.dataset.mode);
  });

  const btnFill = $("#btnPracticeFill");
  if (btnFill) {
    btnFill.onclick = async () => {
      if (CURRENT_MODE !== "practice") return alert("请先选择「练习题全自动」模式");
      if (typeof TASK === "undefined" || !TASK.id) return alert("请先点「一键处理作业」生成答案，再自动填写");
      const info = await refreshMode();
      if (!info || !info.practice_allowed) {
        return alert("当前页面不允许自动填写：\n" + ((info && info.gate && info.gate.reason) || "未知原因"));
      }
      if (!confirm("即将把答案写入当前页面（" + info.current_url + "）。\n不会提交，可随时停止。继续？")) return;
      btnFill.disabled = true;
      btnFill.textContent = "填写中…";
      try {
        const r = await api("/api/practice/fill", {
          method: "POST", body: JSON.stringify({ job_id: TASK.id }),
        });
        $("#practiceMeta").textContent =
          `写入 ${r.written}/${r.total} 题` + (r.has_key ? `，核对一致 ${r.matched}/${r.checks.length}` : "，页面无答案键");
        alert(`自动填写完成\n写入：${r.written}/${r.total}` +
          (r.has_key ? `\n核对：${r.matched}/${r.checks.length} 一致` : "\n（该页面没有答案键，无法自动评分）"));
        if (typeof pollTask === "function") pollTask();
      } catch (e) {
        alert("自动填写被拒绝或失败：\n" + e.message);
      }
      btnFill.disabled = false;
      btnFill.textContent = "自动填写并核对（仅练习模式）";
    };

    const bOpen = $("#btnOpenPractice");
    if (bOpen) {
      bOpen.onclick = async () => {
        try {
          await api("/api/action", { method: "POST", body: JSON.stringify({ type: "goto", url: "http://127.0.0.1:8760/practice" }) });
          refreshMode();
        } catch (e) { alert("打开练习页失败：" + e.message); }
      };
    }
  }

  // 默认辅助模式
  setMode("assist");
});
