# -*- coding: utf-8 -*-
"""10 个 MCP 工具真实调用审计（适配统一返回结构 {ok, tool, data|error}）。"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server.tools import call_tool  # noqa: E402

CASES = [
    ("browser_status", {}, True),
    ("browser_get_page", {"max_elements": 15}, True),
    ("browser_screenshot", {}, True),
    ("browser_scroll", {"dy": 300}, True),
    ("browser_click", {"selector": "#__not_exist__"}, False),   # 预期失败
    ("chaoxing_get_courses", {}, True),
    ("chaoxing_get_assignments", {}, True),
    ("chaoxing_get_assignment_detail", {"href": "https://mooc1.chaoxing.com/"}, True),
    ("chaoxing_extract_questions", {}, True),
    ("ai_analyze_questions", {}, False),                        # 无题目时预期失败
]


async def main() -> int:
    rows, ok_n = [], 0
    for name, args, expect_ok in CASES:
        t0 = time.time()
        env = await call_tool(name, args)
        ms = int((time.time() - t0) * 1000)
        got_ok = bool(env.get("ok"))
        mark = "✓" if got_ok == expect_ok else "✗"
        if got_ok == expect_ok:
            ok_n += 1
        brief = json.dumps(env.get("data", env.get("error")), ensure_ascii=False)[:120]
        rows.append({"tool": name, "ok": got_ok, "expected": expect_ok, "ms": ms, "brief": brief})
        print(f"{mark} {name:32} {ms:5d}ms ok={got_ok:<5} {brief}")

    print(f"\n== 汇总：{ok_n}/{len(CASES)} 符合预期 ==")
    Path("data").mkdir(exist_ok=True)
    Path("data/mcp_tools_audit.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("明细：data/mcp_tools_audit.json")
    return 0 if ok_n == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
