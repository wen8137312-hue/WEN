# -*- coding: utf-8 -*-
"""复制/导出/防错检查测试。"""
from __future__ import annotations

from task.export import export_items, format_item, precheck, type_summary

ITEMS = [
    {"idx": 1, "qtype": "单选题", "stem": "1+1=?", "options": [{"key": "A"}, {"key": "B"}],
     "answer": "A", "confidence": 0.9, "status": "confirmed", "verify_note": ""},
    {"idx": 2, "qtype": "多选题", "stem": "偶数有?", "options": [{"key": "A"}, {"key": "B"}, {"key": "C"}],
     "answer": "AC", "confidence": 0.7, "status": "done", "verify_note": ""},
    {"idx": 3, "qtype": "单选题", "stem": "天空颜色?", "options": [{"key": "A"}, {"key": "B"}],
     "answer": "AB", "confidence": 0.3, "status": "done",
     "verify_note": "二次核对：原结论有误 → B"},
    {"idx": 4, "qtype": "简答题", "stem": "简述进程", "options": [], "answer": "",
     "confidence": 0.0, "status": "failed", "verify_note": "分析失败：超时"},
]


def test_format_item_keeps_index_type_answer():
    line = format_item(ITEMS[0])
    assert "第1题" in line and "单选题" in line and "A" in line


def test_format_markdown():
    line = format_item(ITEMS[0], fmt="markdown")
    assert line.startswith("**第1题**")


def test_export_all_skips_empty_answer():
    r = export_items(ITEMS, mode="all")
    assert r["count"] == 3
    assert r["skipped"] == 1


def test_export_confirmed_only():
    r = export_items(ITEMS, mode="confirmed")
    assert r["count"] == 1 and "第1题" in r["text"]


def test_export_by_type():
    r = export_items(ITEMS, mode="bytype", qtype="多选题")
    assert r["count"] == 1 and "第2题" in r["text"]


def test_export_by_type_requires_qtype():
    try:
        export_items(ITEMS, mode="bytype")
    except ValueError as e:
        assert "题型" in str(e)
    else:
        raise AssertionError("应当抛错")


def test_precheck_blocks_empty_answer():
    r = precheck(ITEMS[3])
    assert r["ok"] is False and r["blocking"]


def test_precheck_flags_conflict_and_low_confidence():
    r = precheck(ITEMS[2])
    assert r["conflict"] is True
    assert any("冲突" in w or "无法确认" in w for w in r["warnings"])
    assert any("置信度" in w for w in r["warnings"])


def test_precheck_multi_choice_issue():
    bad = dict(ITEMS[1], answer="A")
    r = precheck(bad)
    assert any("多选题" in w for w in r["warnings"])


def test_type_summary_counts():
    s = type_summary(ITEMS)
    single = next(x for x in s if x["type"] == "单选题")
    assert single["total"] == 2 and single["confirmed"] == 1
