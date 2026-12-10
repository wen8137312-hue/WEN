# -*- coding: utf-8 -*-
"""联调脚本：验证 Web API 返回的真实数据（中文不乱码）、截图接口、学习通页识别。"""
import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8760"

# 关键：系统代理开着时，urllib 会把 127.0.0.1 的请求也发给代理，导致 502。
# 这里显式禁用代理，只测本机服务。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(path: str, timeout: int = 30):
    with _OPENER.open(BASE + path, timeout=timeout) as r:
        return r.status, r.read(), dict(r.headers)


def main() -> int:
    ok = True

    st, body, hdr = get("/api/health")
    data = json.loads(body.decode("utf-8"))
    print("[health] %s %s" % (st, data))

    st, body, hdr = get("/api/page?max=20")
    page = json.loads(body.decode("utf-8"))
    print("[page] title=%r" % page["title"])
    print("[page] url=%r" % page["url"])
    print("[page] elements=%d/%d" % (len(page["elements"]), page["elementCount"]))
    print("[page] text[:60]=%r" % page["text"][:60])
    if "超星" not in page["title"] and "慕课" not in page["title"]:
        print("  ! 标题里没有中文，可能页面已变化或未登录")
    # 元素信息完整度
    sample = page["elements"][0]
    need = {"tag", "selector", "text", "x", "y"}
    if not need.issubset(sample):
        print("  ! 元素字段缺失:", need - set(sample))
        ok = False

    st, body, hdr = get("/api/screenshot")
    is_jpeg = body[:2] == b"\xff\xd8"
    print("[screenshot] %s bytes=%d jpeg=%s" % (st, len(body), is_jpeg))
    ok = ok and is_jpeg and len(body) > 1000

    st, body, hdr = get("/api/chaoxing/state")
    state = json.loads(body.decode("utf-8"))
    print("[chaoxing/state] %s" % state)
    ok = ok and state["is_chaoxing"] is True

    print("\nRESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
