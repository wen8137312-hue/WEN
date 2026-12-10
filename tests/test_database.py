"""数据库层测试：使用临时文件，不污染真实数据。"""
from __future__ import annotations

import json
from pathlib import Path

from database import db as DB


def test_course_and_assignment(tmp_path: Path):
    conn = DB.connect(tmp_path / "t.db")
    cid = DB.upsert_course(conn, "高等数学", "/c/1", "张老师")
    assert cid > 0
    # 重复插入应更新而不是新增
    cid2 = DB.upsert_course(conn, "高等数学", "/c/1", "李老师")
    assert cid == cid2
    courses = DB.list_courses(conn)
    assert len(courses) == 1
    assert courses[0]["teacher"] == "李老师"

    aid = DB.upsert_assignment(conn, cid, "第一次作业", "未交", "2026-12-20", "/w/1")
    assert aid > 0
    rows = DB.list_assignments(conn)
    assert len(rows) == 1
    assert rows[0]["course_title"] == "高等数学"


def test_questions_and_analysis(tmp_path: Path):
    conn = DB.connect(tmp_path / "t2.db")
    aid = DB.upsert_assignment(conn, None, "作业A", "", "", "/w/a")
    n = DB.save_questions(conn, aid, [
        {"index": 1, "type": "单选题", "stem": "1+1=?", "options": [{"key": "A", "text": "2"}]},
        {"index": 2, "type": "填空题", "stem": "光速约 ____", "options": []},
    ])
    assert n == 2
    qs = DB.list_questions(conn)
    assert len(qs) == 2
    assert isinstance(qs[0]["options"], list)

    DB.save_analysis(conn, None, "deepseek-chat", "思路", "参考", 0.8, "无")
    an = DB.list_analyses(conn)
    assert len(an) == 1
    assert an[0]["model"] == "deepseek-chat"
    assert abs(an[0]["confidence"] - 0.8) < 1e-6


def test_logs(tmp_path: Path):
    conn = DB.connect(tmp_path / "t3.db")
    DB.log(conn, "启动成功")
    DB.log(conn, "出错了", "error")
    logs = DB.list_logs(conn)
    assert len(logs) == 2
    assert logs[0]["message"] == "出错了"  # 倒序
