# -*- coding: utf-8 -*-
"""严格模式（真实页面防误判）测试。"""
from __future__ import annotations

from chaoxing import parser as P

# 真实登录页里出现过的“假题干”素材：JS 片段 + 登录文案
LOGIN_PAGE = """
<html><body>
<div class="login">
  <p>登录方式</p><p>CARSI登录</p>
  <p>我已阅读并同意学习通《隐私政策》《用户协议》</p>
  <script>
    $(function () { var QRCod = 1; });
    /* 位置定制覆盖自定义二维码提示语 */
    document.querySelector('.social-login').style.color = 'red';
  </script>
</div>
</body></html>
"""

# 只有一个题型关键词的弹窗，不足以判定为作业页
ONE_MARKER = """
<div class="notice">本次作业包含单选题与简答题，请认真作答。</div>
"""

REAL_ASSIGN = """
<div class="question">
  <div class="stem">单选题 1. 下列哪项属于操作系统？A. Word B. Linux C. Chrome D. QQ</div>
</div>
<div class="question">
  <div class="stem">简答题 2. 简述进程与线程的区别。</div>
</div>
"""


def test_login_page_has_no_questions_strict():
    assert P.parse_questions(LOGIN_PAGE, strict=True) == []


def test_login_page_loose_also_clean():
    # 宽松模式下也不应把 JS 当题目（因为没有题型关键词）
    assert P.parse_questions(LOGIN_PAGE) == []


def test_one_marker_not_enough_in_strict():
    assert P.parse_questions(ONE_MARKER, strict=True) == []


def test_real_assignment_two_questions():
    qs = P.parse_questions(REAL_ASSIGN, strict=True)
    assert len(qs) == 2
    assert qs[0]["type"] == "单选题"
    assert [o["key"] for o in qs[0]["options"]] == ["A", "B", "C", "D"]
    assert qs[1]["type"] == "简答题"


def test_dedupe_same_stem():
    html = REAL_ASSIGN.replace("简答题 2. 简述进程与线程的区别。", "单选题 1. 下列哪项属于操作系统？A. Word B. Linux C. Chrome D. QQ")
    qs = P.parse_questions(html, strict=True)
    assert len(qs) == 1


def test_junk_detector():
    assert P._looks_like_junk("$(function () { var a = 1; })")
    assert P._looks_like_junk("登录 隐私政策 用户协议 CARSI")
    assert not P._looks_like_junk("简述进程与线程的区别")
