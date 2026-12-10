"""页面定位：在学习通页面上找到某道题并高亮，只做视觉提示。

严格只读：
- 不写输入框、不点按钮、不触发任何提交；
- 只改 CSS（outline / background）并滚动到该题；
- 每次定位前清除上一次的高亮。
"""
from __future__ import annotations

import re
from typing import Any

LOCATE_JS = r"""
(args) => {
  const { stem, mark } = args;
  // 清除上次高亮
  document.querySelectorAll('[data-studymate-located]').forEach(el => {
    el.style.outline = '';
    el.style.backgroundColor = '';
    el.removeAttribute('data-studymate-located');
  });
  const norm = (s) => (s || '').replace(/\s+/g, '').slice(0, 60);
  const target = norm(stem);
  if (!target) return { found: false, reason: '题干为空' };

  const candidates = Array.from(document.querySelectorAll(
    '.question, .TiMu, .timu, .q-body, .stem, li, div'
  ));
  let best = null, bestLen = Infinity;
  for (const el of candidates) {
    const t = norm(el.innerText);
    if (!t || t.length < 6) continue;
    if (t.includes(target) || target.includes(t.slice(0, Math.max(6, t.length)))) {
      if (el.innerText.length < bestLen) { best = el; bestLen = el.innerText.length; }
    }
  }
  if (!best) return { found: false, reason: '页面上没找到匹配题干' };

  best.scrollIntoView({ block: 'center', behavior: 'smooth' });
  best.style.outline = '3px solid #4f8cff';
  best.style.outlineOffset = '4px';
  best.style.backgroundColor = 'rgba(79,140,255,0.10)';
  best.setAttribute('data-studymate-located', mark || '1');
  const r = best.getBoundingClientRect();
  return {
    found: true, tag: best.tagName.toLowerCase(),
    text: (best.innerText || '').slice(0, 120),
    rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }
  };
}
"""

CLEAR_JS = r"""
() => {
  document.querySelectorAll('[data-studymate-located]').forEach(el => {
    el.style.outline = '';
    el.style.backgroundColor = '';
    el.removeAttribute('data-studymate-located');
  });
  return { cleared: true };
}
"""


def normalize_stem(stem: str) -> str:
    return re.sub(r"\s+", "", stem or "")


async def locate_question(controller, stem: str, mark: str = "1") -> dict[str, Any]:
    page = await controller.page()
    result = await page.evaluate(LOCATE_JS, {"stem": stem, "mark": mark})
    if result.get("found"):
        result["hint"] = "已在页面高亮这道题，请自己核对后填写"
    return result


async def clear_highlight(controller) -> dict[str, Any]:
    page = await controller.page()
    return await page.evaluate(CLEAR_JS)
