"""答案总表与导出：纯文本清单 / 详细版（含解析）/ TXT / Markdown / CSV。"""
from __future__ import annotations

import csv
import io
from typing import Any


def _sorted(items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda x: int(x.get("idx", x.get("index", 0)) or 0))


def _answer(it: dict) -> str:
    return (it.get("answer") or it.get("suggestion") or "").strip()


def _qtype(it: dict) -> str:
    return it.get("qtype") or it.get("type", "")


def simple_lines(items: list[dict]) -> list[str]:
    """极简清单：第 1 题：B"""
    out = []
    for it in _sorted(items):
        ans = _answer(it) or "（未作答）"
        out.append(f"第 {it.get('idx', it.get('index'))} 题：{ans}")
    return out


def simple_text(items: list[dict], title: str = "") -> str:
    head = (title + "\n" + "=" * 24 + "\n") if title else ""
    return head + "\n".join(simple_lines(items)) + "\n"


def detailed_markdown(items: list[dict], title: str = "") -> str:
    lines = [f"# {title or '作业答案与解析'}", ""]
    lines.append(f"> 共 {len(items)} 题；答案由 AI 分析 + 二次核验生成，提交前请自行核对。")
    lines.append("")
    for it in _sorted(items):
        idx = it.get("idx", it.get("index"))
        qtype = _qtype(it)
        lines.append(f"## 第 {idx} 题（{qtype}）")
        lines.append("")
        if it.get("stem"):
            lines.append(f"**题目**：{it['stem']}")
            lines.append("")
        opts = it.get("options") or []
        if opts:
            lines.append("**选项**：" + "　".join(f"{o.get('key', '')}. {o.get('text', '')}" for o in opts))
            lines.append("")
        lines.append(f"**答案**：{_answer(it) or '（未作答）'}")
        lines.append("")
        if it.get("reasoning"):
            lines.append(f"**解析**：{it['reasoning']}")
            lines.append("")
        note = (it.get("verify_note") or "").strip()
        if note:
            lines.append(f"**核验/依据**：{note}")
            lines.append("")
        conf = float(it.get("confidence", 0) or 0)
        flag = "需人工确认" if it.get("needs_check") else "可直接使用"
        lines.append(f"**置信度**：{conf:.0%}（{flag}）")
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def to_csv(items: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["题号", "题型", "题目", "选项", "答案", "解析", "核验/依据", "置信度", "是否需人工确认", "状态"])
    for it in _sorted(items):
        opts = " | ".join(f"{o.get('key', '')}.{o.get('text', '')}" for o in (it.get("options") or []))
        w.writerow([
            it.get("idx", it.get("index")), _qtype(it), (it.get("stem") or "").replace("\n", " "),
            opts, _answer(it), (it.get("reasoning") or "").replace("\n", " "),
            (it.get("verify_note") or "").replace("\n", " "),
            f"{float(it.get('confidence', 0) or 0):.2f}",
            "是" if it.get("needs_check") else "否",
            it.get("status", ""),
        ])
    return buf.getvalue()


def build(items: list[dict], fmt: str = "txt", detail: bool = False,
          title: str = "") -> dict[str, Any]:
    """返回 {text, filename, mime}。fmt: txt | md | csv。"""
    fmt = (fmt or "txt").lower()
    if fmt == "csv":
        return {"text": to_csv(items), "filename": "answers.csv", "mime": "text/csv; charset=utf-8"}
    if fmt == "md" or detail:
        text = detailed_markdown(items, title)
        return {"text": text, "filename": "answers.md", "mime": "text/markdown; charset=utf-8"}
    return {"text": simple_text(items, title), "filename": "answers.txt", "mime": "text/plain; charset=utf-8"}
