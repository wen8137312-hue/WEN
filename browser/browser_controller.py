"""浏览器控制层：连接用户已登录的 Edge，读取页面、点击、填表、滚动、截图。

只做“人手上能做的事”，不注入脚本绕过站点校验，不处理验证码。
"""
from __future__ import annotations

import asyncio
import base64
import time
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

SNAPSHOT_JS = r"""
(max) => {
  const out = [];
  const sel = 'a,button,input,textarea,select,[role="button"],[contenteditable="true"]';
  const els = Array.from(document.querySelectorAll(sel));
  function cssPath(el) {
    if (el.id) return '#' + CSS.escape(el.id);
    for (const a of ['data-id','data-name','name']) {
      const v = el.getAttribute(a);
      if (v) return `${el.tagName.toLowerCase()}[${a}="${CSS.escape(v)}"]`;
    }
    let path = [], node = el, depth = 0;
    while (node && node.nodeType === 1 && depth < 4) {
      let tag = node.tagName.toLowerCase();
      const parent = node.parentElement;
      if (parent) {
        const siblings = Array.from(parent.children).filter(c => c.tagName === node.tagName);
        if (siblings.length > 1) tag += `:nth-of-type(${siblings.indexOf(node) + 1})`;
      }
      path.unshift(tag);
      node = parent; depth++;
    }
    return path.join(' > ');
  }
  for (const el of els.slice(0, max)) {
    const r = el.getBoundingClientRect();
    const visible = r.width > 2 && r.height > 2 && getComputedStyle(el).visibility !== 'hidden';
    if (!visible) continue;
    const text = (el.innerText || el.value || el.getAttribute('placeholder') || el.getAttribute('aria-label') || '').trim();
    out.push({
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      text: text.slice(0, 120),
      placeholder: el.getAttribute('placeholder') || '',
      name: el.getAttribute('name') || '',
      id: el.id || '',
      selector: cssPath(el),
      x: Math.round(r.x), y: Math.round(r.y),
      w: Math.round(r.width), h: Math.round(r.height)
    });
  }
  return {
    title: document.title,
    url: location.href,
    text: (document.body ? document.body.innerText : '').slice(0, 20000),
    elements: out,
    elementCount: els.length,
    readyState: document.readyState
  };
}
"""


class BrowserError(RuntimeError):
    pass


class BrowserController:
    def __init__(self, cdp_url: str = "http://127.0.0.1:9222") -> None:
        self.cdp_url = cdp_url
        self._pw = None
        self._browser: Browser | None = None
        self._ctx: BrowserContext | None = None
        self._page: Page | None = None
        self._lock = asyncio.Lock()
        self.last_error = ""

    # ---------- 连接管理 ----------
    async def connect(self) -> Page:
        async with self._lock:
            if self._page and not self._page.is_closed():
                return self._page
            try:
                if not self._pw:
                    self._pw = await async_playwright().start()
                self._browser = await self._pw.chromium.connect_over_cdp(self.cdp_url)
                self._ctx = self._browser.contexts[0] if self._browser.contexts else await self._browser.new_context()
                pages = [p for p in self._ctx.pages if not p.is_closed()]
                self._page = pages[-1] if pages else await self._ctx.new_page()
                self.last_error = ""
                return self._page
            except Exception as e:
                self.last_error = str(e)
                raise BrowserError(f"连接浏览器失败：{e}。请确认已用 --remote-debugging-port 启动 Edge。") from e

    async def page(self) -> Page:
        if self._page and not self._page.is_closed():
            return self._page
        return await self.connect()

    async def close(self) -> None:
        async with self._lock:
            try:
                if self._browser:
                    await self._browser.close()
            except Exception:
                pass
            try:
                if self._pw:
                    await self._pw.stop()
            except Exception:
                pass
            self._browser = self._ctx = self._page = self._pw = None

    async def connected(self) -> bool:
        try:
            p = await self.page()
            _ = p.url
            return True
        except Exception:
            return False

    # ---------- 页面读取 ----------
    async def tabs(self) -> list[dict]:
        """列出当前浏览器上下文里的所有标签页（标题 + URL）。"""
        await self.connect()
        out = []
        for i, p in enumerate(self._ctx.pages if self._ctx else []):
            if p.is_closed():
                continue
            try:
                out.append({"index": i, "title": await p.title(), "url": p.url,
                            "active": p == self._page})
            except Exception:
                out.append({"index": i, "title": "", "url": p.url, "active": False})
        return out

    async def wait_ready(self, timeout: int = 8000, settle: int = 600) -> dict:
        """等待动态内容就绪：先等 networkidle，超时则退化为固定等待。

        学习通大量内容由 ajax 渲染，读 DOM 前必须等一次。
        """
        p = await self.page()
        mode = "networkidle"
        try:
            await p.wait_for_load_state("networkidle", timeout=timeout)
        except Exception:
            mode = "timeout-fallback"
        await p.wait_for_timeout(settle)
        return {"mode": mode, "url": p.url}

    async def snapshot(self, max_elements: int = 400) -> dict[str, Any]:
        p = await self.page()
        data = await p.evaluate(SNAPSHOT_JS, max_elements)
        data["ts"] = int(time.time())
        return data

    async def html(self) -> str:
        p = await self.page()
        return await p.content()

    async def goto(self, url: str, wait: bool = True, timeout: int = 30000) -> dict:
        p = await self.page()
        if not url.startswith(("http://", "https://")):
            raise BrowserError("只允许 http/https 地址")
        if wait:
            await p.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await self.wait_ready()
        else:
            await p.goto(url, timeout=timeout)
        return {"url": p.url, "title": await p.title()}

    # ---------- 交互 ----------
    async def click(self, selector: str, timeout: int = 10000) -> dict:
        p = await self.page()
        await p.click(selector, timeout=timeout)
        await p.wait_for_timeout(300)
        return {"clicked": selector, "url": p.url}

    async def fill(self, selector: str, value: str, timeout: int = 10000) -> dict:
        p = await self.page()
        await p.fill(selector, value, timeout=timeout)
        return {"filled": selector, "length": len(value)}

    async def scroll(self, dy: int = 800, selector: str | None = None) -> dict:
        p = await self.page()
        if selector:
            await p.eval_on_selector(selector, "(el, d) => el.scrollBy(0, d)", dy)
        else:
            await p.mouse.wheel(0, dy)
        await p.wait_for_timeout(200)
        return {"scrolled": dy}

    async def screenshot(self, quality: int = 70) -> bytes:
        p = await self.page()
        return await p.screenshot(type="jpeg", quality=quality, full_page=False)

    async def screenshot_b64(self, quality: int = 70) -> str:
        return base64.b64encode(await self.screenshot(quality)).decode()

    # ---------- 登录态 ----------
    async def login_state(self) -> dict:
        p = await self.page()
        url = p.url
        title = await p.title()
        text = ""
        try:
            text = (await p.evaluate("() => document.body ? document.body.innerText.slice(0,3000) : ''"))
        except Exception:
            pass
        need = ("passport2.chaoxing.com" in url) or ("登录" in text and "手机号" in text)
        return {"url": url, "title": title, "need_login": bool(need),
                "hint": "检测到未登录，请在浏览器窗口里手动扫码/输密码登录，登录后点刷新。" if need else "已登录或无需登录"}
