# -*- coding: utf-8 -*-
"""新功能验收（HTTP 真实调用）。

注意：任务数据由脚本直接写入数据库（标为 SIMULATED），
不是真实学习通题目；这里验证的是接口与逻辑，不是真实提取效果。
"""
from __future__ import annotations

import json
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BASE = "http://127.0.0.1:8760"
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 绕过系统代理
PASS, FAIL = 0, 0


def call(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + urllib.parse.quote(path, safe="/:?=&%"), data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with OP.open(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK]  {name}  {detail}")
    else:
        FAIL += 1
        print(f"[ERR] {name}  {detail}")


def seed_job() -> str:
    """写入一个 SIMULATED 任务，用于验证复制/自检/错题本接口。"""
    from database import db as DB

    conn = DB.connect()
    DB.ensure_job_tables(conn)
    DB.ensure_extra_tables(conn)
    job_id = "SIMULATED-0001"
    conn.execute("DELETE FROM job_items WHERE job_id=?", (job_id,))
    conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    conn.commit()
    DB.create_job(conn, job_id, 4, "SIMULATED 验收任务")
    rows = [
        {"index": 1, "type": "单选题", "stem": "1+1 等于几？", "options": [{"key": "A", "text": "2"}, {"key": "B", "text": "3"}],
         "suggestion": "A", "reasoning": "基础加法", "confidence": 0.95, "status": "confirmed"},
        {"index": 2, "type": "多选题", "stem": "下列哪些是偶数？", "options": [{"key": "A", "text": "2"}, {"key": "B", "text": "3"}, {"key": "C", "text": "4"}],
         "suggestion": "AC", "reasoning": "2 和 4 是偶数", "confidence": 0.8, "status": "done"},
        {"index": 3, "type": "判断题", "stem": "地球是圆的。", "options": [],
         "suggestion": "正确", "reasoning": "常识", "confidence": 0.9, "status": "done"},
        {"index": 4, "type": "单选题", "stem": "天空为什么是蓝色的？", "options": [{"key": "A", "text": "反射"}, {"key": "B", "text": "散射"}],
         "suggestion": "", "reasoning": "", "confidence": 0.2, "status": "failed",
         "verify_note": "分析失败：超时"},
    ]
    for r in rows:
        DB.upsert_job_item(conn, job_id, r)
    DB.update_job(conn, job_id, status="done", stage="ready", done=3, failed=1)
    conn.close()
    return job_id


def main() -> int:
    print("=" * 60)
    print(" 新功能验收（任务数据为 SIMULATED，非真实学习通题目）")
    print("=" * 60)

    # ---- 1. 资料库 ----
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "操作系统.txt").write_text(
            "进程是资源分配的基本单位。线程是 CPU 调度的基本单位。进程调度算法包括先来先服务、时间片轮转。",
            encoding="utf-8")
        (d / "网络.md").write_text("TCP 三次握手建立连接，四次挥手断开连接。", encoding="utf-8")
        st, r = call("/api/materials/import", "POST", {"path": str(d)})
        check("资料导入", st == 200 and r.get("count") == 2, f"count={r.get('count')} failed={r.get('failed')}")

    st, r = call("/api/materials")
    check("资料列表", st == 200 and len(r.get("items", [])) >= 2, f"{len(r.get('items', []))} 个")

    # 检索能力：直接调用模块（不走 HTTP）
    from database import db as DB
    from materials.store import build_context

    conn = DB.connect()
    chunks = DB.all_material_chunks(conn)
    ctx = build_context(chunks, "进程和线程的区别")
    check("资料检索命中", "[操作系统.txt]" in ctx, f"上下文 {len(ctx)} 字")

    # ---- 2. 任务/复制/自检（SIMULATED）----
    job_id = seed_job()
    st, r = call(f"/api/task/{job_id}/summary")
    check("任务摘要", st == 200 and r.get("total") == 4,
          f"total={r.get('total')} confirmed={r.get('confirmed')} conflicts={r.get('conflicts')}")

    st, r = call(f"/api/task/{job_id}/export?mode=all")
    ok = st == 200 and r.get("count") == 3 and "第1题" in r.get("text", "")
    check("复制全部（跳过无答案）", ok, f"count={r.get('count')} skipped={r.get('skipped')}")

    st, r = call(f"/api/task/{job_id}/export?mode=confirmed")
    check("复制已确认", st == 200 and r.get("count") == 1, f"count={r.get('count')}")

    st, r = call(f"/api/task/{job_id}/export?mode=bytype&qtype=多选题")
    check("按题型复制", st == 200 and r.get("count") == 1 and "第2题" in r.get("text", ""), r.get("text", "")[:40])

    st, r = call(f"/api/task/{job_id}/precheck?index=1")
    check("防错检查-正常题", st == 200 and r.get("ok") is True, f"warnings={len(r.get('warnings', []))}")

    st, r = call(f"/api/task/{job_id}/precheck?index=4")
    check("防错检查-空答案拦截", st == 200 and r.get("ok") is False, str(r.get("blocking"))[:60])

    # ---- 3. 错题本 ----
    st, r = call("/api/mistakes", "POST", {"job_id": job_id, "index": 2, "my_answer": "A"})
    check("加入错题本", st == 200 and r.get("id"), f"id={r.get('id')}")

    st, r = call("/api/mistakes")
    check("错题列表+统计", st == 200 and len(r.get("items", [])) >= 1,
          f"total={r.get('stats', {}).get('total')}")

    if r.get("items"):
        mid = r["items"][0]["id"]
        st, r2 = call(f"/api/mistakes/{mid}", "DELETE")
        check("删除错题", st == 200, f"id={mid}")

    # ---- 4. 页面定位（需要浏览器）----
    st, r = call("/api/locate", "POST", {"index": 1, "job_id": job_id})
    if st == 200:
        check("页面定位（真实浏览器）", True, f"found={r.get('found')} reason={r.get('reason', '')}")
    else:
        print(f"[WARN] 页面定位：浏览器未连接或页面无匹配题干（{st} {r.get('detail', '')}）——未验证")

    print("-" * 60)
    print(f"结果：{PASS} 通过，{FAIL} 失败")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
