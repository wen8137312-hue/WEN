# -*- coding: utf-8 -*-
"""真实作业页校准：对比「页面显示的总题数」与「程序提取数」，并保存 HTML 供调规则。

用法（先手动登录，再打开一次作业详情页）：
    python scripts/calibrate.py
    python scripts/calibrate.py --url "https://mooc1.chaoxing.com/mooc-ans/work/doHomeWorkNew?..."
    python scripts/calibrate.py --expect 20
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser.browser_controller import BrowserController   # noqa: E402
from chaoxing.adapter import ChaoxingAdapter                # noqa: E402
from config.settings import load_settings                   # noqa: E402


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    ap.add_argument("--expect", type=int, default=0, help="页面没写总题数时手动指定")
    a = ap.parse_args()

    st = load_settings()
    ctrl = BrowserController(st.cdp_url)
    ad = ChaoxingAdapter(ctrl)
    await ctrl.connect()
    page = await ctrl.page()

    if a.url:
        await ctrl.goto(a.url)
        await asyncio.sleep(2.0)

    state = await ad.page_state()
    print("页面:", json.dumps(state, ensure_ascii=False))

    if state["need_login"] or state["page_kind"] == "login":
        print("\n[阻断] 当前是登录页。请在弹出的 Edge 窗口里手动登录学习通后重试。")
        await ctrl.close()
        return 2

    payload = await ad.extract_questions()
    expected = a.expect or payload.get("expected") or None
    got = payload["count"]

    out = Path("data") / "calibration.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(await ctrl.html(), encoding="utf-8")

    print(f"\n页面类型 : {payload.get('page_kind')}")
    print(f"源自     : {payload.get('sources')}")
    print(f"页面题数 : {expected if expected else '页面上没找到“共 N 题”'}")
    print(f"提取题数 : {got}")
    if expected:
        print(f"结果     : {'一致' if got == expected else f'差 {expected - got} 题，需调规则'}")
    print(f"HTML 已存: {out}")

    for q in payload["questions"][:5]:
        print(f"  [{q['index']}] {q['type']} | {q['stem'][:60]} | 选项 {len(q['options'])}")

    Path("data/questions_last.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n完整结果: data/questions_last.json")
    await ctrl.close()
    return 0 if (expected and got == expected) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
