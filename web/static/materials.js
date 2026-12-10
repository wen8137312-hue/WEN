/* 资料库 + 错题本 */

async function loadMaterials() {
  const box = $("#matList");
  if (!box) return;
  try {
    const r = await api("/api/materials");
    if (!r.items || !r.items.length) {
      box.innerHTML = '<div class="tiny">还没有资料。填入文件或文件夹路径后点「导入」。</div>';
      return;
    }
    box.innerHTML = r.items.map((m) => `
      <div class="item">
        <div class="item-head">
          <div>
            <div class="item-title">${esc(m.name)}</div>
            <div class="item-sub">${esc(m.path)} · ${m.chars} 字 · 分 ${Math.ceil(m.chars / 700)} 段</div>
          </div>
          <button class="btn small ghost" data-delmat="${m.id}">删除</button>
        </div>
      </div>`).join("");
    box.querySelectorAll("[data-delmat]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("确定从资料库移除？不会删除原文件。")) return;
        await api("/api/materials/" + b.dataset.delmat, { method: "DELETE" });
        loadMaterials();
      };
    });
  } catch (e) {
    box.innerHTML = `<div class="tiny">读取失败：${esc(e.message)}</div>`;
  }
}

async function loadMistakes() {
  const box = $("#mistakeList");
  if (!box) return;
  try {
    const r = await api("/api/mistakes");
    const st = r.stats || { total: 0, by_type: [] };
    $("#mistakeStats").textContent =
      `共 ${st.total} 题` + (st.by_type.length ? "：" + st.by_type.map((x) => `${x.qtype} ${x.n}`).join("、") : "");
    if (!r.items || !r.items.length) {
      box.innerHTML = '<div class="tiny">错题本是空的。在「一键处理」页把做错的题点「加入错题本」。</div>';
      return;
    }
    box.innerHTML = r.items.map((m) => `
      <div class="item">
        <div class="item-head">
          <div>
            <div class="item-title"><span class="qtype">${esc(m.qtype)}</span>第 ${m.idx} 题</div>
            <div class="item-sub">${esc(m.stem)}</div>
          </div>
          <button class="btn small ghost" data-delm="${m.id}">移除</button>
        </div>
        <div class="item-sub"><b>我的答案</b>：${esc(m.my_answer || "—")}　<b>AI 建议</b>：${esc(m.ai_answer || "—")}</div>
        <div class="item-sub"><b>知识点/依据</b>：${esc(m.knowledge || "—")}</div>
        ${m.note ? `<div class="item-sub"><b>备注</b>：${esc(m.note)}</div>` : ""}
      </div>`).join("");
    box.querySelectorAll("[data-delm]").forEach((b) => {
      b.onclick = async () => {
        await api("/api/mistakes/" + b.dataset.delm, { method: "DELETE" });
        loadMistakes();
      };
    });
  } catch (e) {
    box.innerHTML = `<div class="tiny">读取失败：${esc(e.message)}</div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const bImp = $("#btnMatImport");
  if (bImp) {
    bImp.onclick = async () => {
      const p = ($("#matPath").value || "").trim();
      if (!p) return alert("请填写文件或文件夹路径");
      bImp.disabled = true;
      bImp.textContent = "导入中…";
      try {
        const r = await api("/api/materials/import", {
          method: "POST", body: JSON.stringify({ path: p }),
        });
        const fail = (r.failed || []).map((f) => f.file + "：" + f.error).join("\n");
        alert(`成功导入 ${r.count} 个文件` + (fail ? `\n失败 ${r.failed.length} 个：\n${fail}` : ""));
        loadMaterials();
      } catch (e) {
        alert("导入失败：" + e.message);
      }
      bImp.disabled = false;
      bImp.textContent = "导入";
    };
    $("#btnMatRefresh").onclick = loadMaterials;
    $("#btnMistakeRefresh").onclick = loadMistakes;
    loadMaterials();
    loadMistakes();
  }
});
