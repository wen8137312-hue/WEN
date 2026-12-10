# -*- coding: utf-8 -*-
"""模式 B 端到端测试：在真实浏览器里打开本地练习页，自动填写并核对。

这是真实浏览器测试（不是桩）：用本机 Edge（channel=msedge）加载真实 HTML，
点真实单选/多选/判断控件、写真实输入框，再从页面读取真实状态评分。
若本机没有 Edge，测试会 skip 并说明原因。
"""
from __future__ import annotations

import asyncio
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from practice import guard
from practice.filler import fill_and_check
from practice.page import QUESTIONS, build_page


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a):  # 安静
        pass

    def do_GET(self):
        body = build_page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def local_page_url():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}/practice"
    srv.shutdown()


class _Shim:
    """把 playwright Page 包装成 fill_and_check 需要的 controller 接口。"""

    def __init__(self, page):
        self._page = page

    async def page(self):
        return self._page


def _edge_available() -> bool:
    try:
        from browser.edge_manager import find_edge

        return bool(find_edge())
    except Exception:
        return False


@pytest.mark.skipif(not _edge_available(), reason="本机没有 Microsoft Edge，跳过真实浏览器测试")
def test_fill_and_grade_on_real_page(local_page_url):
    from playwright.async_api import async_playwright

    items = [
        {"index": q["id"], "type": q["type"], "stem": q["stem"], "answer": q["answer"]}
        for q in QUESTIONS
    ]

    async def scenario():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel="msedge", headless=True)
            page = await browser.new_page()
            await page.goto(local_page_url, wait_until="domcontentloaded")
            res = await fill_and_check(_Shim(page), items)
            await browser.close()
            return res

    result = asyncio.run(scenario())

    assert result["gate"]["ok"] is True
    assert result["written"] == len(items), result["filled"]
    assert result["has_key"] is True
    assert result["matched"] == len(items), result["checks"]
    # 页面真实状态与答案键一致
    assert result["actual"]["1"] == "B"
    assert result["actual"]["2"] == "AC"


def test_blocked_on_chaoxing_url():
    class _P:
        url = "https://mooc1.chaoxing.com/work/doHomeWorkNew"
        frames = []

    shim = _Shim(_P())

    async def run():
        await fill_and_check(shim, [{"index": 1, "type": "单选题", "stem": "x", "answer": "A"}])

    with pytest.raises(PermissionError):
        asyncio.run(run())


def test_guard_and_filler_agree_on_localhost(local_page_url):
    assert guard.check_target(local_page_url)["ok"] is True
