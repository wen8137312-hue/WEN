"""学习通适配层：把浏览器页面转成结构化数据。

只读取页面（课程、作业、题目），不代填、不代交。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from browser.browser_controller import BrowserController
from chaoxing import parser as P

COURSE_LIST_URL = "https://mooc1.chaoxing.com/visit/interaction"
HOME_URL = "https://i.chaoxing.com/base"
ASSIGNMENT_LIST_HINTS = ("作业", "任务", "work")


class ChaoxingAdapter:
    def __init__(self, controller: BrowserController) -> None:
        self.c = controller
        self.debug: list[str] = []

    def _log(self, msg: str) -> None:
        self.debug.append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        self.debug = self.debug[-200:]

    # ---------- 状态 ----------
    async def page_state(self) -> dict:
        p = await self.c.page()
        html = await self.c.html()
        url = p.url
        kind = P.detect_page(html, url)
        # 登录态判断：页面出现“登录”且没有“退出/我的课程”等已登录特征
        text = ""
        try:
            text = await p.evaluate("() => document.body ? document.body.innerText.slice(0,1500) : ''")
        except Exception:
            text = ""
        logged_out_hint = ("登录" in text[:300]) and ("退出" not in text) and ("我的课程" not in text)
        need_login = P.is_login_url(url, html) or logged_out_hint
        self._log(f"页面识别：{kind} url={url} need_login={need_login}")
        return {
            "url": url,
            "title": await p.title(),
            "is_chaoxing": P.is_chaoxing(url),
            "page_kind": kind,
            "need_login": bool(need_login),
            "hint": "未登录：请在浏览器窗口里手动登录（扫码/账号），登录后再操作。" if need_login else "已登录或无需登录",
        }

    # ---------- 课程 ----------
    async def get_courses(self, goto_list: bool = True) -> list[dict]:
        if goto_list:
            try:
                await self.c.goto(COURSE_LIST_URL)
                await asyncio_sleep(1.5)
            except Exception as e:
                self._log(f"打开课程列表失败：{e}")
        html = await self.c.html()
        courses = P.parse_courses(html)
        self._log(f"解析到课程 {len(courses)} 门")
        if not courses:
            # 兜底：当前页若已是课程页，再解析一次
            st = await self.page_state()
            self._log(f"未解析到课程，当前页类型 {st['page_kind']}")
        return courses

    # ---------- 章节 ----------
    async def get_chapters(self) -> list[dict]:
        html = await self.c.html()
        items = P.parse_chapters(html)
        self._log(f"解析到章节 {len(items)} 条")
        return items

    # ---------- 作业 ----------
    async def get_assignments(self, url: str | None = None) -> list[dict]:
        if url:
            await self.c.goto(url)
            await asyncio_sleep(1.5)
        html = await self.c.html()
        items = P.parse_assignments(html)
        self._log(f"解析到作业 {len(items)} 条")
        return items

    async def open_assignment(self, href: str) -> dict:
        if href and not href.startswith(("http://", "https://")):
            if href.startswith("/"):
                href = "https://mooc1.chaoxing.com" + href
        r = await self.c.goto(href)
        await asyncio_sleep(1.5)
        self._log(f"打开作业：{r.get('title')}")
        return r

    # ---------- 题目 ----------
    async def extract_questions(self, assignment: dict | None = None, deep: bool = True) -> dict:
        """提取题目。

        deep=True 时同时扫描所有 iframe（学习通作业常把题目放在 iframe 里），
        以 (stem 前 80 字) 去重合并。
        """
        p = await self.c.page()
        html = await self.c.html()
        kind = P.detect_page(html, p.url)
        if kind in ("login", "course_list"):
            self._log(f"当前页类型 {kind}，不是作业详情页，跳过题目提取")
            return {"assignment": assignment or {}, "questions": [], "count": 0,
                    "url": p.url, "page_kind": kind,
                    "reason": "当前页不是作业详情页（可能未登录或停在了列表页）"}

        questions = P.parse_questions(html, strict=True)
        sources = [{"source": "main", "count": len(questions)}]

        if deep:
            for i, fr in enumerate(p.frames):
                if fr == p.main_frame:
                    continue
                try:
                    fh = await fr.content()
                except Exception as e:
                    sources.append({"source": f"frame{i}", "error": str(e)[:80]})
                    continue
                fq = P.parse_questions(fh, strict=True)
                sources.append({"source": f"frame{i}:{fr.url[:60]}", "count": len(fq)})
                questions.extend(fq)

        questions = P._dedupe(questions)
        expected = P.count_hint(html)
        self._log(f"解析到题目 {len(questions)} 道（主文档 + {len(p.frames) - 1} 个 iframe）")
        payload = P.to_json_payload(questions, assignment)
        payload["url"] = p.url
        payload["page_kind"] = kind
        payload["sources"] = sources
        payload["expected"] = expected
        if expected:
            payload["match"] = (len(questions) == expected)
            if not payload["match"]:
                payload["gap"] = expected - len(questions)
        return payload

    def save_json(self, payload: dict, out_dir: str | Path = "data") -> str:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        name = f"questions_{time.strftime('%Y%m%d_%H%M%S')}.json"
        path = d / name
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log(f"题目已保存：{path}")
        return str(path)


async def asyncio_sleep(sec: float) -> None:
    import asyncio
    await asyncio.sleep(sec)
