"""模式 B：练习题自动填写与核对。

安全前提：调用方必须先通过 practice.guard.check_target()；
本模块自身也会再校验一次（双保险），学习通域名直接抛错。
"""
from __future__ import annotations

from typing import Any

from practice import guard

FILL_JS = r"""
(items) => {
  const norm = s => (s || '').replace(/\s+/g, '');
  const results = [];
  for (const item of items) {
    const idx = item.index;
    const ans = (item.answer || '').trim();
    const qtype = item.type || '';
    let block = document.querySelector(`.q[data-qid="${idx}"]`);
    if (!block) {
      // 退化：按题干前 20 字找容器
      const target = norm(item.stem).slice(0, 20);
      if (target) {
        block = Array.from(document.querySelectorAll('.q, .question, .TiMu'))
          .find(el => norm(el.innerText).includes(target)) || null;
      }
    }
    if (!block) { results.push({ index: idx, filled: false, reason: '页面上找不到该题' }); continue; }

    let method = '';
    if (qtype.includes('单选') || qtype.includes('判断')) {
      const radios = Array.from(block.querySelectorAll('input[type=radio]'));
      const want = ans.replace(/[^A-Za-z\u4e00-\u9fff]/g, '');
      const hit = radios.find(r => r.value === want) ||
                  radios.find(r => norm(r.parentElement.innerText).includes(want));
      if (hit) { hit.click(); method = 'radio'; }
    } else if (qtype.includes('多选')) {
      const boxes = Array.from(block.querySelectorAll('input[type=checkbox]'));
      const want = ans.toUpperCase().replace(/[^A-H]/g, '');
      for (const ch of want) {
        const hit = boxes.find(b => b.value === ch) ||
                    boxes.find(b => norm(b.parentElement.innerText).includes(ch));
        if (hit) { hit.click(); method = 'checkbox'; }
      }
    } else if (qtype.includes('填空')) {
      const inp = block.querySelector('input[type=text]');
      if (inp) { inp.focus(); inp.value = ans; inp.dispatchEvent(new Event('input', {bubbles: true})); method = 'text'; }
    } else {
      const ta = block.querySelector('textarea');
      if (ta) { ta.focus(); ta.value = ans; ta.dispatchEvent(new Event('input', {bubbles: true})); method = 'textarea'; }
    }
    results.push({ index: idx, filled: !!method, method, value: ans });
  }
  return results;
}
"""

READ_JS = r"""
() => {
  if (typeof window.__readAnswers === 'function') return window.__readAnswers();
  const out = {};
  document.querySelectorAll('.q').forEach(block => {
    const qid = block.dataset.qid;
    const radios = block.querySelectorAll('input[type=radio]:checked');
    const boxes = block.querySelectorAll('input[type=checkbox]:checked');
    const blank = block.querySelector('input[type=text]');
    const short = block.querySelector('textarea');
    if (radios.length) out[qid] = radios[0].value;
    else if (boxes.length) out[qid] = Array.from(boxes).map(b => b.value).sort().join('');
    else if (blank) out[qid] = blank.value.trim();
    else if (short) out[qid] = short.value.trim();
    else out[qid] = '';
  });
  return out;
}
"""

GRADE_JS = r"""
() => (typeof window.__grade === 'function' ? window.__grade() : null)
"""

KEY_JS = r"""
() => (typeof KEY !== 'undefined' ? KEY : null)
"""


def normalize_answer(value: str) -> str:
    return "".join((value or "").split()).upper()


async def fill_and_check(controller, items: list[dict], allowlist: list[str] | None = None) -> dict[str, Any]:
    page = await controller.page()
    url = page.url

    # 主页面 + 所有 iframe 联合校验：防止 iframe 套壳/重定向绕过
    frame_urls = []
    for fr in page.frames:
        try:
            frame_urls.append(fr.url)
        except Exception:
            continue
    gate = guard.check_target_deep(url, frame_urls, allowlist)
    if not gate["ok"]:
        raise PermissionError(gate["reason"])

    payload = [{"index": it["index"], "type": it.get("type", ""), "stem": it.get("stem", ""),
                "answer": (it.get("answer") or "").strip()} for it in items]

    filled = await page.evaluate(FILL_JS, payload)
    await page.wait_for_timeout(300)
    actual = await page.evaluate(READ_JS)

    key = await page.evaluate(KEY_JS)
    checks = []
    if key:
        for it in payload:
            expect = normalize_answer(key.get(str(it["index"]), ""))
            got = normalize_answer(actual.get(str(it["index"]), ""))
            checks.append({
                "index": it["index"],
                "expected": key.get(str(it["index"]), ""),
                "actual": actual.get(str(it["index"]), ""),
                "match": bool(expect) and got == expect,
            })

    written = sum(1 for f in filled if f.get("filled"))
    matched = sum(1 for c in checks if c["match"])
    return {
        "url": url,
        "gate": gate,
        "filled": filled,
        "written": written,
        "total": len(payload),
        "actual": actual,
        "has_key": bool(key),
        "checks": checks,
        "matched": matched,
        "score": (f"{matched}/{len(checks)}" if checks else ""),
        "note": "填写与评分均来自页面真实状态，未使用固定答案。",
    }
