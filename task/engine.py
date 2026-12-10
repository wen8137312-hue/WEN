"""任务引擎：一键处理作业的编排、进度、暂停/恢复/取消、断点续处理。

阶段：
    extract  读取题目（由调用方先完成，引擎接收题目列表）
    analyze  逐题 AI 分析（可暂停、失败可重试）
    verify   对低置信度题二次核对
    check    确定性自检（格式/数量）
    ready    等待用户审核确认

设计要点：
- 每处理完一题就落库，进程重启后可恢复；
- 暂停/取消是协作式的，在每题之间检查标志；
- 单题失败不影响其他题，失败项可单独重试。
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any, Callable

from ai.answer_check import summarize, validate_item
from ai.answer_analyzer import AnswerAnalyzer
from ai.model_client import AIError
from database import db as DB

STAGE_ANALYZE = "analyze"
STAGE_VERIFY = "verify"
STAGE_CHECK = "check"
STAGE_READY = "ready"

STATUS_RUNNING = "running"
STATUS_PAUSED = "paused"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"


class JobManager:
    """单例式任务管理器（由 web 层持有）。"""

    def __init__(self, conn, analyzer: AnswerAnalyzer,
                 materials_provider: Callable[[], list[dict]] | None = None) -> None:
        self.conn = conn
        self.analyzer = analyzer
        self.materials_provider = materials_provider
        self._tasks: dict[str, asyncio.Task] = {}
        self._pause: dict[str, bool] = {}
        self._cancel: dict[str, bool] = {}

    def _context_for(self, q: dict) -> str:
        """用课程资料检索出的片段作为分析依据（可能为空）。"""
        if not self.materials_provider:
            return ""
        try:
            from materials.store import build_context

            chunks = self.materials_provider() or []
            if not chunks:
                return ""
            return build_context(chunks, f"{q.get('stem', '')} {q.get('type', '')}")
        except Exception:
            return ""

    # ---------- 查询 ----------
    def status(self, job_id: str) -> dict | None:
        job = DB.get_job(self.conn, job_id)
        if not job:
            return None
        items = DB.get_job_items(self.conn, job_id)
        job["items"] = items
        job["paused"] = bool(self._pause.get(job_id))
        job["cancelled"] = bool(self._cancel.get(job_id))
        job["pending"] = max(0, int(job.get("total") or 0) - int(job.get("done") or 0)
                             - int(job.get("failed") or 0))
        return job

    def history(self, limit: int = 20) -> list[dict]:
        return DB.list_jobs(self.conn, limit)

    # ---------- 生命周期 ----------
    def start(self, questions: list[dict], context: str = "",
              title: str = "", mode: str = "assist") -> str:
        if not questions:
            raise ValueError("没有题目可处理")
        job_id = time.strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6]
        DB.create_job(self.conn, job_id, len(questions), context or title)
        for q in questions:
            DB.upsert_job_item(self.conn, job_id, {
                "index": q.get("index"), "type": q.get("type", ""), "stem": q.get("stem", ""),
                "options": q.get("options", []), "suggestion": "", "reasoning": "",
                "confidence": 0.0, "needs_check": True, "status": "pending",
            })
        if mode not in ("assist", "practice"):
            mode = "assist"
        DB.update_job(self.conn, job_id, status=STATUS_RUNNING, stage=STAGE_ANALYZE, mode=mode)
        self._pause[job_id] = False
        self._cancel[job_id] = False
        task = asyncio.create_task(self._run(job_id, questions))
        self._tasks[job_id] = task
        return job_id

    def pause(self, job_id: str) -> None:
        if not DB.get_job(self.conn, job_id):
            raise ValueError("任务不存在")
        self._pause[job_id] = True
        DB.update_job(self.conn, job_id, status=STATUS_PAUSED)

    def resume(self, job_id: str) -> None:
        if job_id not in self._tasks or self._tasks[job_id].done():
            job = DB.get_job(self.conn, job_id)
            if not job:
                raise ValueError("任务不存在")
            items = DB.get_job_items(self.conn, job_id)
            questions = [{"index": i["idx"], "type": i["qtype"], "stem": i["stem"],
                          "options": i["options"]} for i in items]
            self._pause[job_id] = False
            self._cancel[job_id] = False
            if mode not in ("assist", "practice"):
                mode = "assist"
            DB.update_job(self.conn, job_id, status=STATUS_RUNNING, stage=STAGE_ANALYZE, mode=mode)
            self._tasks[job_id] = asyncio.create_task(self._run(job_id, questions))
            return
        self._pause[job_id] = False
        DB.update_job(self.conn, job_id, status=STATUS_RUNNING)

    def cancel(self, job_id: str) -> None:
        if not DB.get_job(self.conn, job_id):
            raise ValueError("任务不存在")
        self._cancel[job_id] = True
        self._pause[job_id] = False
        DB.update_job(self.conn, job_id, status=STATUS_CANCELLED)
        t = self._tasks.get(job_id)
        if t and not t.done():
            t.cancel()

    # ---------- 单题操作 ----------
    async def retry_item(self, job_id: str, index: int) -> dict:
        items = DB.get_job_items(self.conn, job_id)
        target = next((i for i in items if i["idx"] == index), None)
        if not target:
            raise ValueError(f"题目 {index} 不存在")
        q = {"index": index, "type": target["qtype"], "stem": target["stem"],
             "options": target["options"]}
        item = await self._analyze_one(q, context="")
        DB.upsert_job_item(self.conn, job_id, item)
        self._recount(job_id)
        return item

    def update_item(self, job_id: str, index: int, answer: str | None = None,
                    status: str | None = None) -> dict:
        items = DB.get_job_items(self.conn, job_id)
        target = next((i for i in items if i["idx"] == index), None)
        if not target:
            raise ValueError(f"题目 {index} 不存在")
        # 注意：DB 列名是 answer，引擎内部统一用 suggestion 传给 upsert
        new_answer = target["answer"] if answer is None else answer
        new_status = target["status"] if status is None else status
        payload = {
            "index": target["idx"], "type": target["qtype"], "stem": target["stem"],
            "options": target["options"], "suggestion": new_answer,
            "reasoning": target["reasoning"], "confidence": target["confidence"],
            "needs_check": bool(target["needs_check"]), "status": new_status,
            "verify_note": target["verify_note"],
        }
        issues = validate_item({"type": payload["type"], "suggestion": new_answer,
                                "options": payload["options"], "stem": payload["stem"],
                                "confidence": payload["confidence"]})
        payload["verify_note"] = ("自检：" + "；".join(issues)) if issues else ""
        if issues:
            payload["needs_check"] = True
        DB.upsert_job_item(self.conn, job_id, payload)
        payload["answer"] = new_answer
        return payload

    def confirm_all(self, job_id: str) -> int:
        items = DB.get_job_items(self.conn, job_id)
        n = 0
        for it in items:
            if it["status"] != "confirmed" and (it.get("answer") or "").strip():
                it["status"] = "confirmed"
                DB.upsert_job_item(self.conn, job_id, it)
                n += 1
        return n

    # ---------- 内部 ----------
    def _recount(self, job_id: str) -> None:
        items = DB.get_job_items(self.conn, job_id)
        done = sum(1 for i in items if i["status"] in ("done", "confirmed", "failed"))
        failed = sum(1 for i in items if i["status"] == "failed")
        DB.update_job(self.conn, job_id, done=done, failed=failed)

    async def _analyze_one(self, q: dict, context: str = "", retries: int = 2) -> dict:
        last_err = ""
        for attempt in range(retries + 1):
            try:
                res = await self.analyzer.analyze([q], context, verify=False)
                item = res["items"][0]
                item["status"] = "done"
                if context:
                    # 记录本次分析是否用到了课程资料
                    used = []
                    for line in context.splitlines():
                        if line.startswith("[") and "]" in line:
                            used.append(line[1:line.index("]")])
                    if used:
                        item["verify_note"] = "依据资料：" + "、".join(sorted(set(used))[:3])
                return item
            except Exception as e:   # 任何异常都算这一题失败，不影响其它题
                last_err = f"{type(e).__name__}: {e}"
                await asyncio.sleep(0.6 * (attempt + 1))
        return {"index": q.get("index"), "type": q.get("type", ""), "stem": q.get("stem", ""),
                "options": q.get("options", []), "suggestion": "", "reasoning": "",
                "confidence": 0.0, "needs_check": True, "status": "failed",
                "verify_note": f"分析失败：{last_err}"[:200]}

    async def _run(self, job_id: str, questions: list[dict]) -> None:
        try:
            existing = {i["idx"]: i for i in DB.get_job_items(self.conn, job_id)}
            todo = [q for q in questions
                    if existing.get(q["index"], {}).get("status") not in ("done", "confirmed")]

            for q in todo:
                if self._cancel.get(job_id):
                    DB.update_job(self.conn, job_id, status=STATUS_CANCELLED)
                    return
                while self._pause.get(job_id):
                    await asyncio.sleep(0.5)
                    if self._cancel.get(job_id):
                        DB.update_job(self.conn, job_id, status=STATUS_CANCELLED)
                        return
                item = await self._analyze_one(q, context=self._context_for(q))
                DB.upsert_job_item(self.conn, job_id, item)
                self._recount(job_id)

            # 复核阶段
            DB.update_job(self.conn, job_id, stage=STAGE_VERIFY)
            items = DB.get_job_items(self.conn, job_id)
            low = [{"index": i["idx"], "type": i["qtype"], "stem": i["stem"],
                    "options": i["options"], "suggestion": i["answer"],
                    "reasoning": i["reasoning"], "confidence": i["confidence"],
                    "needs_check": bool(i["needs_check"]), "note": i["verify_note"]}
                   for i in items if i["needs_check"] and i["status"] != "failed"]
            if low:
                try:
                    info = await self.analyzer.verify(low, low)
                    for it in low:
                        DB.upsert_job_item(self.conn, job_id, {
                            "index": it["index"], "type": it["type"], "stem": it["stem"],
                            "options": it["options"], "suggestion": it["suggestion"],
                            "reasoning": it["reasoning"], "confidence": it["confidence"],
                            "needs_check": it.get("needs_check"), "status": "done",
                            "verify_note": it.get("verify_note", ""),
                        })
                    DB.update_job(self.conn, job_id, context=json.dumps(info, ensure_ascii=False)[:500])
                except Exception as e:
                    DB.update_job(self.conn, job_id, error=f"复核失败：{e}"[:200])

            # 自检阶段
            DB.update_job(self.conn, job_id, stage=STAGE_CHECK)
            items = [{"index": i["idx"], "type": i["qtype"], "stem": i["stem"],
                      "options": i["options"], "suggestion": i["answer"],
                      "confidence": i["confidence"]} for i in DB.get_job_items(self.conn, job_id)]
            summary = summarize(items)
            for idx, issues in summary["detail"].items():
                target = next(i for i in DB.get_job_items(self.conn, job_id) if i["idx"] == idx)
                target["verify_note"] = "自检：" + "；".join(issues)
                target["needs_check"] = True
                DB.upsert_job_item(self.conn, job_id, target)

            self._recount(job_id)
            DB.update_job(self.conn, job_id, stage=STAGE_READY, status=STATUS_DONE)
        except asyncio.CancelledError:
            DB.update_job(self.conn, job_id, status=STATUS_CANCELLED)
            raise
        except Exception as e:  # 兜底：任何异常都要落库，不能只留内存
            DB.update_job(self.conn, job_id, status=STATUS_FAILED, error=str(e)[:300])
