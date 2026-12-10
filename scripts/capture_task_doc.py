# -*- coding: utf-8 -*-
"""抓取「一键处理」页截图（面板需已启动）。"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.async_api import async_playwright  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        page = await ctx.new_page()
        await page.set_viewport_size({"width": 1440, "height": 900})
        await page.goto("http://127.0.0.1:8760/", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        await page.click("button[data-tab='task']")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT / "panel_task.png"))
        await page.close()
    print("已保存", OUT / "panel_task.png")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
