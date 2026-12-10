"""解析层单元测试：不依赖浏览器与网络。"""
from __future__ import annotations

from chaoxing import parser as P

COURSE_HTML = """
<div class="course-list">
  <a href="https://mooc1.chaoxing.com/visit/courselistdata?courseId=111" class="courseName">高等数学</a>
  <a href="https://mooc1.chaoxing.com/visit/courselistdata?courseId=222" class="courseName">大学英语</a>
  <a href="/other/page">帮助中心</a>
</div>
"""

ASSIGN_HTML = """
<ul>
  <li><a href="/work/1">第一次作业</a><span>未交</span><span>截止：2026-12-20 23:59</span></li>
  <li><a href="/work/2">第二次作业</a><span>已完成</span><span>截止：2026-12-10 23:59</span></li>
</ul>
"""

QUESTION_HTML = """
<div class="question">
  <div class="stem">单选题 1. 中国首都是哪座城市？A. 北京 B. 上海 C. 广州 D. 深圳</div>
</div>
<div class="question">
  <div class="stem">填空题 2. 光在真空中的速度约为 ____ m/s。</div>
</div>
"""


def test_parse_courses():
    courses = P.parse_courses(COURSE_HTML)
    titles = [c["title"] for c in courses]
    assert "高等数学" in titles
    assert "大学英语" in titles
    assert "帮助中心" not in titles


def test_parse_assignments():
    items = P.parse_assignments(ASSIGN_HTML)
    assert len(items) == 2
    a = items[0]
    assert "第一次作业" in a["title"]
    assert a["status"] == "未交"
    assert a["due"].startswith("2026-12-20")
    assert items[1]["status"] == "已完成"


def test_parse_questions_single_choice():
    qs = P.parse_questions(QUESTION_HTML)
    assert len(qs) == 2
    q1 = qs[0]
    assert q1["type"] == "单选题"
    assert "首都" in q1["stem"]
    keys = [o["key"] for o in q1["options"]]
    assert keys[:4] == ["A", "B", "C", "D"]
    assert "北京" in q1["options"][0]["text"]


def test_parse_questions_fill_blank():
    qs = P.parse_questions(QUESTION_HTML)
    q2 = qs[1]
    assert q2["type"] == "填空题"
    assert "____" in q2["stem"]
    assert q2["options"] == []


def test_detect_page():
    assert P.detect_page(ASSIGN_HTML) == "assignment_list"
    assert P.detect_page(QUESTION_HTML, "https://mooc1.chaoxing.com/work/doHomeWork") == "assignment_detail"
    assert P.detect_page("<div>请输入手机号</div>", "https://passport2.chaoxing.com/login") == "login"


def test_is_chaoxing():
    assert P.is_chaoxing("https://mooc1.chaoxing.com/work/list")
    assert not P.is_chaoxing("https://www.baidu.com")


def test_to_json_payload():
    qs = P.parse_questions(QUESTION_HTML)
    payload = P.to_json_payload(qs, {"title": "第一次作业"})
    assert payload["count"] == 2
    assert payload["assignment"]["title"] == "第一次作业"
