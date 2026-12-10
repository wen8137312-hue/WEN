# -*- coding: utf-8 -*-
"""模式 B 真实端到端：真实浏览器 + 真实本地练习页。

步骤：
1. 让调试 Edge 打开 http://127.0.0.1:8760/practice
2. 写入一个 SIMULATED 任务（题目来自练习页本身，答案为其答案键）
3. 调用 /api/practice/fill，检查实际写入与评分
4. 再把浏览器切到 mooc1.chaoxing.com，确认被 403 拦截
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BASE = "http://127.0.0.1:8760"
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
JOB = "SIMULATED-PRACTICE"
PASS = FAIL = 0


def call(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + urllib.parse.quote(path, safe="/:?=&%"), data=data,
                                 method=method, headers={"Content-Type": "application/json"})
    try:
        with OP.open(req, timeout=90) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def check(name, cond, detail=""):
    global PASS, FAIL
    print(("[OK]  " if cond else "[ERR] ") + f"{name}  {detail}")
    PASS += 1 if cond else 0
    FAIL += 0 if cond else 1


def seed():
    from database import db as DB
    from practice.page import QUESTIONS

    conn = DB.connect()
    DB.ensure_job_tables(conn)
    conn.execute("DELETE FROM job_items WHERE job_id=?", (JOB,))
    conn.execute("DELETE FROM jobs WHERE id=?", (JOB,))
    conn.commit()
    DB.create_job(conn, JOB, len(QUESTIONS), "SIMULATED 练习题")
    for q in QUESTIONS:
        DB.upsert_job_item(conn, JOB, {
            "index": q["id"], "type": q["type"], "stem": q["stem"],
            "options": [{"key": o[0], "text": o} for o in q["options"]],
            "suggestion": q["answer"], "reasoning": "练习页答案键", "confidence": 0.9,
            "status": "confirmed",
        })
    DB.update_job(conn, JOB, status="done", stage="ready", done=len(QUESTIONS), mode="practice")
    conn.close()


def main() -> int:
    print("=" * 62)
    print(" 模式 B 端到端（真实浏览器 + 本地练习页；任务数据标注 SIMULATED）")
    print("=" * 62)

    st, r = call("/api/action", "POST", {"type": "goto", "url": "http://127.0.0.1:8760/practice"})
    check("打开本地练习页", st == 200, f"{r.get('title', '')}")

    st, r = call("/api/mode")
    check("模式闸门判定（本机）", st == 200 and r.get("practice_allowed") is True,
          f"gate={r.get('gate', {}).get('level')}")

    seed()
    st, r = call("/api/practice/fill", "POST", {"job_id": JOB})
    ok = st == 200 and r.get("written") == r.get("total")
    check("自动填写", ok, f"written={r.get('written')}/{r.get('total')}")
    if st == 200:
        check("自动核对与评分", r.get("matched") == len(r.get("checks", [])) and r.get("has_key"),
              f"score={r.get('score')}")
        actual = r.get("actual", {})
        check("读到真实页面状态", actual.get("1") == "B" and actual.get("2") == "AC",
              f"q1={actual.get('1')} q2={actual.get('2')}")

    # 学习通域名必须被拒
    st, r = call("/api/action", "POST", {"type": "goto", "url": "https://mooc1.chaoxing.com/"})
    time.sleep(2)
    st2, r2 = call("/api/practice/fill", "POST", {"job_id": JOB})
    check("学习通页面被拒绝自动填写", st2 == 403, f"HTTP={st2} {str(r2.get('detail', ''))[:50]}")

    print("-" * 62)
    print(f"结果：{PASS} 通过，{FAIL} 失败")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
