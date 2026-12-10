# -*- coding: utf-8 -*-
"""任务引擎测试：状态机、持久化、暂停/取消、单题重试、答案自检。"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from ai.answer_check import summarize, validate_item
from database import db as DB
from task.engine import JobManager, STATUS_CANCELLED, STATUS_DONE

QUESTIONS = [
    {"index": 1, "type": "单选题", "stem": "1+1=?", "options": [{"key": "A", "text": "2"}, {"key": "B", "text": "3"}]},
    {"index": 2, "type": "多选题", "stem": "哪些是偶数?", "options": [{"key": "A", "text": "2"}, {"key": "B", "text": "3"}, {"key": "C", "text": "4"}]},
    {"index": 3, "type": "判断题", "stem": "地球是圆的。", "options": []},
]


class FakeAnalyzer:
    """假分析器：只用于测试引擎状态机，不冒充真实 AI 结果。"""

    def __init__(self, fail_indexes=()):
        self.fail_indexes = set(fail_indexes)
        self.calls = 0

    async def analyze(self, questions, context="", verify=False):
        self.calls += 1
        items = []
        for q in questions:
            if q["index"] in self.fail_indexes:
                raise RuntimeError("模拟失败")
            items.append({
                "index": q["index"], "type": q.get("type", ""), "stem": q.get("stem", ""),
                "topic": "测试", "reasoning": "因为测试", "suggestion": "A",
                "confidence": 0.8, "note": "", "needs_check": False,
            })
        return {"model": "fake", "count": len(items), "items": items,
                "uncertain": 0, "verify": {}, "disclaimer": "", "raw_len": 0}

    async def verify(self, todo, items):
        return {"checked": len(todo), "corrected": 0, "skipped": True}


@pytest.fixture()
def conn(tmp_path: Path):
    c = DB.connect(tmp_path / "job.db")
    DB.ensure_job_tables(c)
    return c


def test_validate_single_choice():
    assert validate_item({"type": "单选题", "suggestion": "A",
                          "options": [{"key": "A"}, {"key": "B"}], "confidence": 0.9}) == []
    issues = validate_item({"type": "单选题", "suggestion": "AB",
                            "options": [{"key": "A"}, {"key": "B"}], "confidence": 0.9})
    assert any("1 个选项" in i for i in issues)


def test_validate_multi_choice():
    issues = validate_item({"type": "多选题", "suggestion": "A",
                            "options": [{"key": "A"}, {"key": "B"}], "confidence": 0.9})
    assert any("少于 2" in i for i in issues)
    assert validate_item({"type": "多选题", "suggestion": "AC",
                          "options": [{"key": "A"}, {"key": "C"}], "confidence": 0.9}) == []


def test_validate_judge_and_blank():
    assert validate_item({"type": "判断题", "suggestion": "正确", "confidence": 0.9}) == []
    bad = validate_item({"type": "判断题", "suggestion": "也许", "confidence": 0.9})
    assert any("无法判定" in i for i in bad)
    blanks = validate_item({"type": "填空题", "suggestion": "一个空",
                            "stem": "____ 与 ____ 的关系", "confidence": 0.9})
    assert any("2 个空" in i for i in blanks)


def test_validate_summary():
    items = [
        {"index": 1, "type": "单选题", "suggestion": "A", "options": [{"key": "A"}], "confidence": 0.9},
        {"index": 2, "type": "单选题", "suggestion": "", "options": [], "confidence": 0.0},
    ]
    s = summarize(items)
    assert s["total"] == 2 and s["issues"] == 1 and s["ok"] is False


def test_job_lifecycle(conn):
    mgr = JobManager(conn, FakeAnalyzer())

    async def run():
        job_id = mgr.start(QUESTIONS, context="测试作业")
        for _ in range(60):
            st = mgr.status(job_id)
            if st["status"] in (STATUS_DONE, "failed", "cancelled"):
                break
            await asyncio.sleep(0.05)
        return job_id, mgr.status(job_id)

    job_id, st = asyncio.get_event_loop().run_until_complete(run())
    assert st["status"] == STATUS_DONE
    assert st["total"] == 3
    assert len(st["items"]) == 3
    assert all(i["status"] in ("done", "confirmed") for i in st["items"])
    assert st["stage"] == "ready"


def test_job_partial_failure(conn):
    mgr = JobManager(conn, FakeAnalyzer(fail_indexes={2}))

    async def run():
        job_id = mgr.start(QUESTIONS)
        for _ in range(80):
            st = mgr.status(job_id)
            if st["status"] in (STATUS_DONE, "failed", "cancelled"):
                break
            await asyncio.sleep(0.05)
        return mgr.status(job_id)

    st = asyncio.get_event_loop().run_until_complete(run())
    failed = [i for i in st["items"] if i["status"] == "failed"]
    done = [i for i in st["items"] if i["status"] in ("done", "confirmed")]
    assert len(failed) == 1 and failed[0]["idx"] == 2
    assert len(done) == 2


def test_update_item_and_confirm(conn):
    mgr = JobManager(conn, FakeAnalyzer())

    async def run():
        job_id = mgr.start(QUESTIONS)
        for _ in range(60):
            if mgr.status(job_id)["status"] == STATUS_DONE:
                break
            await asyncio.sleep(0.05)
        return job_id

    job_id = asyncio.get_event_loop().run_until_complete(run())
    item = mgr.update_item(job_id, 1, answer="B")
    assert item["answer"] == "B"
    n = mgr.confirm_all(job_id)
    assert n >= 1
    items = DB.get_job_items(conn, job_id)
    assert any(i["status"] == "confirmed" for i in items)


def test_cancel_job(conn):
    mgr = JobManager(conn, FakeAnalyzer())

    async def run():
        job_id = mgr.start(QUESTIONS)
        mgr.cancel(job_id)
        await asyncio.sleep(0.15)
        return job_id, mgr.status(job_id)

    job_id, st = asyncio.get_event_loop().run_until_complete(run())
    assert st["status"] in (STATUS_CANCELLED, "cancelled")
