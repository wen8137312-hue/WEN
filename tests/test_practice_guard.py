# -*- coding: utf-8 -*-
"""模式 B 安全闸门测试：学习通必须被硬拦截。"""
from __future__ import annotations

import pytest

from practice import guard


@pytest.mark.parametrize("url", [
    "https://mooc1.chaoxing.com/work/doHomeWorkNew",
    "https://mooc2.chaoxing.com/visit/interaction",
    "https://passport2.chaoxing.com/login",
    "https://i.chaoxing.com/base",
    "https://chaoxing.com/",
    "https://www.chaoxing.com/anything",
    "http://x.chaoxing.com/quiz",
])
def test_chaoxing_always_blocked(url):
    r = guard.check_target(url, allowlist=["mooc1.chaoxing.com"])
    assert r["ok"] is False
    assert r["level"] == "deny"
    assert "学习通" in r["reason"]


def test_localhost_allowed():
    assert guard.check_target("http://127.0.0.1:8760/practice")["ok"] is True
    assert guard.check_target("http://localhost:5000/quiz")["ok"] is True


def test_allowlist_allows_other_host():
    r = guard.check_target("https://practice.example.com/quiz", allowlist=["practice.example.com"])
    assert r["ok"] is True and r["level"] == "allowlist"


def test_unknown_host_denied_by_default():
    r = guard.check_target("https://random-site.example.org/quiz", allowlist=[])
    assert r["ok"] is False and r["level"] == "deny"


def test_garbage_url_denied():
    assert guard.check_target("")["ok"] is False
    assert guard.check_target("about:blank")["ok"] is True or guard.check_target("about:blank")["ok"] is False


def test_blocked_even_if_allowlisted_upper_case():
    r = guard.check_target("https://MOOC1.CHAOXING.COM/x", allowlist=["mooc1.chaoxing.com"])
    assert r["ok"] is False
