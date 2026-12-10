"""答案自检：不依赖 AI 的确定性校验，用于发现格式/数量错误。

这是"双重检查"的第一层（第二层是 AI 复核）。
"""
from __future__ import annotations

import re
from typing import Any

LETTER_RE = re.compile(r"[A-H]")
JUDGE_TRUE = ("正确", "对", "是", "T", "True", "√", "✓")
JUDGE_FALSE = ("错误", "错", "否", "F", "False", "×", "✗")


def _letters(text: str) -> list[str]:
    return LETTER_RE.findall((text or "").upper())


def validate_item(item: dict[str, Any]) -> list[str]:
    """返回问题列表；空列表表示通过自检。"""
    issues: list[str] = []
    qtype = (item.get("type") or "").strip()
    answer = (item.get("suggestion") or "").strip()
    options = item.get("options") or []
    keys = [str(o.get("key", "")).upper() for o in options if o.get("key")]

    if not answer:
        issues.append("答案为空")
        return issues

    if "单选" in qtype:
        letters = _letters(answer)
        if len(letters) != 1:
            issues.append(f"单选题应有且仅有 1 个选项，实际识别到 {len(letters)} 个：{letters}")
        elif keys and letters[0] not in keys:
            issues.append(f"选项 {letters[0]} 不在题目选项中（{','.join(keys)}）")

    elif "多选" in qtype:
        letters = _letters(answer)
        if len(letters) < 2:
            issues.append(f"多选题答案少于 2 个选项：{letters}")
        dup = {x for x in letters if letters.count(x) > 1}
        if dup:
            issues.append(f"多选题答案有重复选项：{sorted(dup)}")
        if keys:
            outside = [x for x in letters if x not in keys]
            if outside:
                issues.append(f"选项 {outside} 不在题目选项中")

    elif "判断" in qtype:
        up = answer.upper()
        is_t = any(w and w.upper() in up for w in JUDGE_TRUE)
        is_f = any(w and w.upper() in up for w in JUDGE_FALSE)
        if is_t and is_f:
            issues.append("判断题答案同时包含“对/错”，需人工确认")
        elif not (is_t or is_f):
            issues.append(f"判断题答案无法判定对错：{answer[:20]}")

    elif "填空" in qtype:
        blanks = len(re.findall(r"_{2,}|（\s*）|\(\s*\)", item.get("stem", "")))
        parts = [p for p in re.split(r"[;；、,，/]", answer) if p.strip()]
        if blanks >= 2 and len(parts) < blanks:
            issues.append(f"题干有 {blanks} 个空，答案只给出 {len(parts)} 段")
        if len(answer) > 300:
            issues.append("填空答案过长，可能误判为简答题")

    elif "简答" in qtype or "论述" in qtype:
        if len(answer) < 15:
            issues.append(f"简答题答案过短（{len(answer)} 字），可能不完整")

    if item.get("confidence", 0) < 0.5:
        issues.append(f"置信度偏低（{item.get('confidence', 0):.2f}）")
    return issues


def summarize(items: list[dict]) -> dict:
    """统计整份作业的自检结果。"""
    detail = {}
    bad = 0
    for it in items:
        issues = validate_item(it)
        if issues:
            bad += 1
            detail[it.get("index")] = issues
    return {"total": len(items), "issues": bad, "detail": detail,
            "ok": bad == 0}
