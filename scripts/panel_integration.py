# -*- coding: utf-8 -*-
"""面板与浏览器的端到端联调：所有请求都走真实 HTTP 接口。

覆盖：健康检查 → 状态 → 跳转 → 读页面 → 截图 → 学习通状态 → 提取题目 → 日志。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8760"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 绕开系统代理


def call(path: str, method: str = "GET", body: dict | None = None, timeout: int = 60):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def js(raw: bytes):
    return json.loads(raw.decode("utf-8"))


def main() -> int:
    rows = []

    def step(name, ok, detail):
        rows.append((name, ok, detail))
        print(("[OK]  " if ok else "[ERR] ") + f"{name:26} {detail}")

    st, raw = call("/api/health")
    step("health", st == 200, f"{st} {js(raw)}")

    st, raw = call("/api/status")
    d = js(raw)
    step("status", st == 200, f"connected={d['browser_connected']} cdp={d['edge']['cdp_open']}")

    st, raw = call("/api/action", "POST", {"type": "goto", "url": "https://mooc1.chaoxing.com/"})
    step("action.goto", st == 200, f"{st} {js(raw).get('title', '')}")

    time.sleep(1)
    st, raw = call("/api/page?max=15")
    d = js(raw)
    step("page", st == 200 and len(d["elements"]) > 0,
         f"title={d['title']!r} elements={len(d['elements'])}")

    st, raw = call("/api/screenshot")
    step("screenshot", st == 200 and raw[:2] == b"\xff\xd8", f"{st} {len(raw)}B jpeg={raw[:2] == b'\xff\xd8'}")

    st, raw = call("/api/chaoxing/state")
    d = js(raw)
    step("chaoxing.state", st == 200, f"kind={d['page_kind']} need_login={d['need_login']}")

    st, raw = call("/api/chaoxing/extract", "POST")
    d = js(raw)
    step("chaoxing.extract", st == 200,
         f"count={d.get('count')} reason={d.get('payload', {}).get('reason', '-')}")

    st, raw = call("/api/logs")
    d = js(raw)
    step("logs", st == 200 and len(d["items"]) > 0, f"{len(d['items'])} 条")

    print("\n== 汇总 ==")
    ok = sum(1 for _, o, _ in rows if o)
    print(f"{ok}/{len(rows)} 通过")
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
