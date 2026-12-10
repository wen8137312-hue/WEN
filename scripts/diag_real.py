# -*- coding: utf-8 -*-
"""真实环境联调诊断：把当前页面状态、登录态、可提取数量一次性打出来。

用法：
    python scripts/diag_real.py                 # 只看当前页
    python scripts/diag_real.py --goto URL      # 先跳转再看
    python scripts/diag_real.py --dump out.html # 同时保存真实页面 HTML
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser.browser_controller import BrowserController      # noqa: E402
from chaoxing import parser as P                              # noqa: E402
from chaoxing.adapter import ChaoxingAdapter                   # noqa: E402
from config.settings import load_settings                      # noqa: E402


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--goto", default="")
    ap.add_argument("--dump", default="")
    a = ap.parse_args()

    st = load_settings()
    ctrl = BrowserController(st.cdp_url)
    ad = ChaoxingAdapter(ctrl)

    await ctrl.connect()
    page = await ctrl.page()

    if a.goto:
        await ctrl.goto(a.goto)
        await asyncio.sleep(2.0)

    state = await ad.page_state()
    print("== 页面 ==")
    print(json.dumps(state, ensure_ascii=False, indent=2))

    html = await ctrl.html()
    if a.dump:
        Path(a.dump).write_text(html, encoding="utf-8")
        print(f"\nHTML 已保存：{a.dump}  ({len(html)} 字符)")

    print("\n== 解析结果 ==")
    courses = P.parse_courses(html)
    assigns = P.parse_assignments(html)
    questions = P.parse_questions(html)
    print(f"课程 {len(courses)} 条，作业 {len(assigns)} 条，题目 {len(questions)} 道")

    if courses:
        for c in courses[:8]:
            print(f"  [课程] {c['title']}  {c['href'][:90]}")
    if assigns:
        for x in assigns[:8]:
            print(f"  [作业] {x['title']} | {x['status']} | {x['due']}")
    if questions:
        for q in questions[:8]:
            print(f"  [题目{q['index']}] {q['type']} | {q['stem'][:60]} | 选项 {len(q['options'])} 个")

    # iframe 探测（真实作业页常见）
    frames = page.frames
    if len(frames) > 1:
        print(f"\n== 检测到 {len(frames)} 个 frame ==")
        for i, f in enumerate(frames):
            print(f"  [{i}] {f.url[:110]}")
            try:
                fh = await f.content()
                fq = P.parse_questions(fh)
                print(f"       该 frame 解析到题目 {len(fq)} 道，HTML {len(fh)} 字符")
            except Exception as e:
                print(f"       读取失败：{e}")

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
