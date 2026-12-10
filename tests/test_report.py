# -*- coding: utf-8 -*-
"""答案总表 / 导出 / iframe 防绕过 / 课程资料加权 测试。"""
from __future__ import annotations

import csv
import io

from materials import store
from practice import guard
from task.report import build, detailed_markdown, simple_lines, simple_text, to_csv

ITEMS = [
    {"idx": 2, "qtype": "多选题", "stem": "偶数有？", "options": [{"key": "A", "text": "2"}, {"key": "C", "text": "4"}],
     "answer": "AC", "reasoning": "2 和 4 是偶数", "confidence": 0.8, "needs_check": False,
     "verify_note": "二次核对：结论一致", "status": "confirmed"},
    {"idx": 1, "qtype": "单选题", "stem": "1+1=?", "options": [{"key": "A", "text": "1"}, {"key": "B", "text": "2"}],
     "answer": "B", "reasoning": "基础加法", "confidence": 0.95, "needs_check": False,
     "verify_note": "", "status": "confirmed"},
    {"idx": 3, "qtype": "判断题", "stem": "地球是圆的", "options": [], "answer": "", "reasoning": "",
     "confidence": 0.0, "needs_check": True, "verify_note": "分析失败：超时", "status": "failed"},
]


def test_simple_lines_sorted_and_marked():
    lines = simple_lines(ITEMS)
    assert lines[0].startswith("第 1 题")
    assert lines[1].startswith("第 2 题")
    assert "（未作答）" in lines[2]


def test_simple_text_with_title():
    text = simple_text(ITEMS, title="第一次作业")
    assert "第一次作业" in text and "第 2 题：AC" in text


def test_detailed_markdown_contains_all_parts():
    md = detailed_markdown(ITEMS, "测试作业")
    assert "## 第 1 题（单选题）" in md
    assert "**答案**：B" in md
    assert "**解析**：基础加法" in md
    assert "二次核对" in md
    assert "需人工确认" in md  # 第 3 题


def test_csv_export_parses():
    out = to_csv(ITEMS)
    rows = list(csv.reader(io.StringIO(out)))
    assert rows[0][0] == "题号"
    assert len(rows) == 4  # 表头 + 3 题
    assert rows[1][4] == "B"  # 按题号排序后第一行是第 1 题


def test_build_formats():
    assert build(ITEMS, "txt")["filename"] == "answers.txt"
    assert build(ITEMS, "md")["filename"] == "answers.md"
    assert build(ITEMS, "csv")["filename"] == "answers.csv"
    assert build(ITEMS, "txt", detail=True)["filename"] == "answers.md"


# ---------- iframe 防绕过 ----------

def test_frames_blocked_when_any_chaoxing():
    r = guard.check_target_deep("http://127.0.0.1:8760/practice",
                                ["http://127.0.0.1:8760/practice",
                                 "https://mooc1.chaoxing.com/work/doHomeWork"])
    assert r["ok"] is False
    assert "frame" in r["reason"]


def test_frames_ok_when_all_local():
    r = guard.check_target_deep("http://127.0.0.1:8760/practice", ["http://127.0.0.1:8760/practice"])
    assert r["ok"] is True


def test_redirect_style_url_variants_blocked():
    for u in ["https://mooc1.chaoxing.com.evil.com/x", "https://passport2.chaoxing.com/x",
              "http://i.chaoxing.com/base"]:
        assert guard.check_target_deep(u, [])["ok"] is False, u


# ---------- 课程资料加权 ----------

def test_course_weighting_prefers_same_course():
    chunks = [
        {"source": "操作系统.pdf", "course": "操作系统", "text": "进程调度算法：先来先服务、时间片轮转。"},
        {"source": "网络.pdf", "course": "计算机网络", "text": "进程之间的通信需要 TCP 或 UDP。"},
    ]
    hits = store.search(chunks, "进程调度", top_k=2, course="操作系统")
    assert hits[0]["course"] == "操作系统"


def test_build_context_shows_course():
    chunks = [{"source": "操作系统.pdf", "course": "操作系统", "text": "进程调度：时间片轮转。"}]
    ctx = store.build_context(chunks, "进程调度", course="操作系统")
    assert "[操作系统.pdf · 操作系统]" in ctx
