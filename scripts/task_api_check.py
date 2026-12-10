# -*- coding: utf-8 -*-
"""任务接口契约测试（真实 HTTP）：不依赖 AI Key，验证错误路径与历史接口。"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8760"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def main() -> int:
    fails = 0

    st, d = call("/api/task/history")
    print(("[OK]  " if st == 200 else "[ERR] ") + f"GET /api/task/history -> {st} items={len(d.get('items', []))}")
    fails += 0 if st == 200 else 1

    st, d = call("/api/task/start", "POST", {"context": ""})
    ok = st == 400 and "还没有题目" in str(d.get("detail", ""))
    print(("[OK]  " if ok else "[ERR] ") + f"POST /api/task/start（无题目）-> {st} {d.get('detail', '')}")
    fails += 0 if ok else 1

    st, d = call("/api/task/not-exist-job")
    ok = st == 404
    print(("[OK]  " if ok else "[ERR] ") + f"GET /api/task/not-exist -> {st}")
    fails += 0 if ok else 1

    st, d = call("/api/task/not-exist-job/pause", "POST")
    ok = st in (400, 404)
    print(("[OK]  " if ok else "[ERR] ") + f"POST 不存在任务 pause -> {st}")
    fails += 0 if ok else 1

    print("\n结果:", "PASS" if fails == 0 else f"FAIL({fails})")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
