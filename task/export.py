"""答案导出与复制格式：单题、批量、按题型，保留题号与必要信息。"""
from __future__ import annotations

from typing import Any

TYPE_ORDER = ["单选题", "多选题", "判断题", "填空题", "简答题", "论述题"]


def _conflict(item: dict) -> bool:
    note = (item.get("verify_note") or "")
    return ("原结论有误" in note) or ("冲突" in note) or ("无法确认" in note)


def precheck(item: dict) -> dict[str, Any]:
    """复制前检查：题号/答案/题型是否自洽，是否低置信度或存在冲突。"""
    from ai.answer_check import validate_item

    answer = (item.get("answer") or item.get("suggestion") or "").strip()
    issues = validate_item({
        "type": item.get("qtype") or item.get("type", ""),
        "suggestion": answer,
        "options": item.get("options") or [],
        "stem": item.get("stem", ""),
        "confidence": item.get("confidence", 0),
    })
    hard = []
    if not answer:
        hard.append("这道题还没有答案")
    if item.get("qtype") or item.get("type"):
        qtype = item.get("qtype") or item.get("type")
        if answer and "单选" in qtype and len([c for c in answer if c.isalpha()]) > 1:
            hard.append("单选题答案包含多个字母")
    if _conflict(item):
        issues.append("复核阶段结论有冲突或无法确认")
    return {
        "ok": not hard,
        "blocking": hard,
        "warnings": issues,
        "confidence": item.get("confidence", 0),
        "needs_check": bool(item.get("needs_check")),
        "conflict": _conflict(item),
    }


def format_item(item: dict, fmt: str = "plain", with_index: bool = True) -> str:
    idx = item.get("idx", item.get("index"))
    qtype = item.get("qtype") or item.get("type", "")
    answer = (item.get("answer") or item.get("suggestion") or "").strip()
    stem = (item.get("stem") or "").strip()
    head = f"第{idx}题" if with_index else "题"
    if fmt == "markdown":
        line = f"**{head}**（{qtype}）：{answer}"
        return line + (f"\n> {stem[:80]}" if stem else "")
    line = f"{head}（{qtype}）：{answer}"
    return line


def export_items(items: list[dict], mode: str = "all", qtype: str = "",
                 fmt: str = "plain", header: str = "") -> dict[str, Any]:
    """mode: all | confirmed | bytype；返回 {text, count, skipped}。"""
    rows = list(items)
    if mode == "confirmed":
        rows = [r for r in rows if r.get("status") == "confirmed"]
    elif mode == "bytype":
        if not qtype:
            raise ValueError("按题型复制需要指定题型")
        rows = [r for r in rows if qtype in (r.get("qtype") or r.get("type", ""))]

    usable = [r for r in rows if (r.get("answer") or r.get("suggestion") or "").strip()]
    skipped = len(rows) - len(usable)
    usable.sort(key=lambda r: (r.get("idx", r.get("index", 0)) or 0))

    lines = []
    if header:
        lines.append(header)
    for r in usable:
        lines.append(format_item(r, fmt))
    return {"text": "\n".join(lines), "count": len(usable), "skipped": skipped,
            "mode": mode, "qtype": qtype, "format": fmt}


def type_summary(items: list[dict]) -> list[dict[str, Any]]:
    """按题型统计数量与已确认数，供界面展示"按题型复制"按钮。"""
    stats: dict[str, dict[str, int]] = {}
    for it in items:
        t = (it.get("qtype") or it.get("type") or "未知")
        s = stats.setdefault(t, {"total": 0, "confirmed": 0, "has_answer": 0})
        s["total"] += 1
        if it.get("status") == "confirmed":
            s["confirmed"] += 1
        if (it.get("answer") or it.get("suggestion") or "").strip():
            s["has_answer"] += 1
    out = [{"type": k, **v} for k, v in stats.items()]
    out.sort(key=lambda x: TYPE_ORDER.index(x["type"]) if x["type"] in TYPE_ORDER else 99)
    return out
