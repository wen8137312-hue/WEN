"""本地控制面板：FastAPI 服务 + 单页前端。

启动：python main.py web
"""
from __future__ import annotations

import base64
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ai.answer_analyzer import AnswerAnalyzer
from ai.model_client import AIError, ModelClient
from browser import edge_manager
from browser.browser_controller import BrowserController, BrowserError
from chaoxing.adapter import ChaoxingAdapter
from config.settings import load_settings, public_settings, save_settings
from database import db as DB
from task.engine import JobManager

BASE = Path(__file__).resolve().parent
app = FastAPI(title="StudyMate", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE / "templates"))


class State:
    def __init__(self) -> None:
        self.settings = load_settings()
        self.controller = BrowserController(self.settings.cdp_url)
        self.adapter = ChaoxingAdapter(self.controller)
        self.client = ModelClient(self.settings)
        self.analyzer = AnswerAnalyzer(self.client)
        self.conn: sqlite3.Connection = DB.connect()
        self.last_questions: dict[str, Any] = {}
        self.last_analysis: dict[str, Any] = {}
        self.last_json_path = ""
        self.jobs = JobManager(self.conn, self.analyzer,
                               materials_provider=lambda: DB.all_material_chunks(self.conn))

    def reload_settings(self) -> None:
        self.settings = load_settings()
        self.controller = BrowserController(self.settings.cdp_url)
        self.adapter = ChaoxingAdapter(self.controller)
        self.client = ModelClient(self.settings)
        self.analyzer = AnswerAnalyzer(self.client)
        self.jobs = JobManager(self.conn, self.analyzer,
                               materials_provider=lambda: DB.all_material_chunks(self.conn))


S = State()


def log(msg: str, level: str = "info") -> None:
    DB.log(S.conn, msg, level)


# ---------- 页面 ----------
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ---------- 状态 ----------
@app.get("/api/status")
async def api_status():
    st = edge_manager.status(9222, S.settings.edge_user_data_dir)
    connected = await S.controller.connected()
    page = None
    tabs = []
    if connected:
        try:
            p = await S.controller.page()
            page = {"url": p.url, "title": await p.title()}
            tabs = await S.controller.tabs()
        except Exception:
            pass
    return {
        "edge": st,
        "browser_connected": connected,
        "page": page,
        "tabs": tabs,
        "settings": public_settings(S.settings),
        "questions_loaded": len(S.last_questions.get("questions", [])),
        "analysis_loaded": len(S.last_analysis.get("items", [])),
    }


@app.post("/api/browser/launch")
async def api_launch():
    r = edge_manager.launch_debug_edge(S.settings.edge_user_data_dir, 9222, S.settings.start_url)
    log(f"启动调试 Edge：{r}")
    if not r.get("ok"):
        raise HTTPException(400, r.get("error", "启动失败"))
    return r


@app.post("/api/browser/connect")
async def api_connect():
    try:
        await S.controller.connect()
        p = await S.controller.page()
        log(f"已连接浏览器：{p.url}")
        return {"ok": True, "url": p.url, "title": await p.title(), "tabs": await S.controller.tabs()}
    except BrowserError as e:
        log(str(e), "error")
        raise HTTPException(400, str(e))


@app.post("/api/browser/reconnect")
async def api_reconnect():
    try:
        await S.controller.close()
        S.controller = BrowserController(S.settings.cdp_url)
        S.adapter = ChaoxingAdapter(S.controller)
        await S.controller.connect()
        p = await S.controller.page()
        log(f"已重新连接浏览器：{p.url}")
        return {"ok": True, "url": p.url, "title": await p.title(),
                "tabs": await S.controller.tabs()}
    except BrowserError as e:
        log(str(e), "error")
        raise HTTPException(400, str(e))


@app.post("/api/browser/stop")
async def api_stop():
    """断开与浏览器的连接（不会关闭你的 Edge 窗口）。"""
    try:
        await S.controller.close()
        S.controller = BrowserController(S.settings.cdp_url)
        S.adapter = ChaoxingAdapter(S.controller)
        S.last_questions = {}
        log("已断开浏览器连接")
        return {"ok": True, "connected": False, "hint": "连接已断开，Edge 窗口保持打开"}
    except Exception as e:
        raise HTTPException(500, f"断开失败：{e}")


class ActionIn(BaseModel):
    type: str
    selector: str | None = None
    value: str | None = None
    url: str | None = None
    dy: int = 800


@app.post("/api/action")
async def api_action(a: ActionIn):
    try:
        if a.type == "goto":
            if not a.url:
                raise HTTPException(400, "缺少 url")
            r = await S.controller.goto(a.url)
            log(f"跳转 {a.url}")
            return r
        if a.type == "click":
            if not a.selector:
                raise HTTPException(400, "缺少 selector")
            r = await S.controller.click(a.selector)
            log(f"点击 {a.selector}")
            return r
        if a.type == "fill":
            if not a.selector:
                raise HTTPException(400, "缺少 selector")
            r = await S.controller.fill(a.selector, a.value or "")
            log(f"填写 {a.selector}")
            return r
        if a.type == "scroll":
            r = await S.controller.scroll(a.dy, a.selector)
            log(f"滚动 {a.dy}")
            return r
        raise HTTPException(400, f"不支持的动作 {a.type}")
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/page")
async def api_page(max: int = 400):
    try:
        await S.controller.wait_ready()
        return await S.controller.snapshot(max)
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/tabs")
async def api_tabs():
    try:
        return {"tabs": await S.controller.tabs()}
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/screenshot")
async def api_screenshot():
    try:
        data = await S.controller.screenshot(S.settings.screenshot_quality)
        return Response(content=data, media_type="image/jpeg")
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/export")
async def api_export(kind: str = "questions"):
    """导出 JSON 文件（浏览器直接下载）。"""
    if kind == "questions":
        payload = S.last_questions or {"questions": [], "note": "还没有提取题目"}
    elif kind == "analysis":
        payload = S.last_analysis or {"items": [], "note": "还没有分析结果"}
    else:
        raise HTTPException(400, "kind 只能是 questions 或 analysis")
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    name = f"studymate_{kind}_{time.strftime('%Y%m%d_%H%M%S')}.json"
    return Response(content=body.encode("utf-8"), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/history")
async def api_history(limit: int = 50):
    return {"items": DB.list_analyses(S.conn, limit)}


# ---------- 学习通 ----------
@app.get("/api/chaoxing/state")
async def api_cx_state():
    try:
        return await S.adapter.page_state()
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/chaoxing/courses")
async def api_cx_courses(goto: bool = True):
    try:
        courses = await S.adapter.get_courses(goto_list=goto)
        state = await S.adapter.page_state()
        for c in courses:
            DB.upsert_course(S.conn, c["title"], c.get("href", ""), c.get("teacher", ""))
        log(f"采集课程 {len(courses)} 门")
        return {"count": len(courses), "courses": courses,
                "need_login": state.get("need_login", False), "hint": state.get("hint", "")}
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/chaoxing/chapters")
async def api_cx_chapters():
    try:
        items = await S.adapter.get_chapters()
        return {"count": len(items), "items": items}
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.get("/api/chaoxing/assignments")
async def api_cx_assignments(url: str | None = None):
    try:
        items = await S.adapter.get_assignments(url)
        for it in items:
            DB.upsert_assignment(S.conn, None, it["title"], it.get("status", ""), it.get("due", ""), it.get("href", ""))
        log(f"采集作业 {len(items)} 条")
        return {"count": len(items), "items": items, "url": url or ""}
    except BrowserError as e:
        raise HTTPException(400, str(e))


class OpenIn(BaseModel):
    href: str


@app.post("/api/chaoxing/open")
async def api_cx_open(o: OpenIn):
    try:
        return await S.adapter.open_assignment(o.href)
    except BrowserError as e:
        raise HTTPException(400, str(e))


@app.post("/api/chaoxing/extract")
async def api_cx_extract():
    try:
        payload = await S.adapter.extract_questions()
        path = S.adapter.save_json(payload)
        S.last_json_path = path
        S.last_questions = payload
        qid = None
        if payload.get("questions"):
            qid = DB.upsert_assignment(S.conn, None, payload.get("title") or "未命名作业",
                                       "", "", payload.get("url", ""))
        n = DB.save_questions(S.conn, qid, payload.get("questions", []))
        log(f"提取题目 {n} 道，保存到 {path}")
        return {"count": n, "payload": payload, "json_path": path,
                "expected": payload.get("expected"), "match": payload.get("match"),
                "debug": S.adapter.debug[-20:]}
    except BrowserError as e:
        raise HTTPException(400, str(e))


# ---------- AI ----------
class AnalyzeIn(BaseModel):
    context: str = ""
    verify: bool = True


@app.post("/api/ai/analyze")
async def api_ai_analyze(a: AnalyzeIn):
    qs = S.last_questions.get("questions") or []
    if not qs:
        raise HTTPException(400, "还没有题目，请先在学习通作业页点“提取题目”")
    try:
        result = await S.analyzer.analyze(qs, a.context, verify=a.verify)
    except AIError as e:
        log(str(e), "error")
        raise HTTPException(400, str(e))
    S.last_analysis = result
    for it in result["items"]:
        DB.save_analysis(S.conn, None, result["model"], it["reasoning"], it["suggestion"],
                         it["confidence"], it["note"])
    log(f"AI 分析完成：{result['count']} 题，其中 {result['uncertain']} 题需人工复核")
    return result


@app.get("/api/questions")
async def api_questions():
    return {"items": DB.list_questions(S.conn), "last": S.last_questions}


@app.get("/api/analyses")
async def api_analyses():
    return {"items": DB.list_analyses(S.conn), "last": S.last_analysis}


@app.get("/api/logs")
async def api_logs(limit: int = 200):
    return {"items": DB.list_logs(S.conn, limit), "adapter": S.adapter.debug[-50:]}


# ---------- 一键处理作业（任务引擎）----------
class TaskStartIn(BaseModel):
    context: str = ""
    title: str = ""


@app.post("/api/task/start")
async def api_task_start(t: TaskStartIn):
    qs = S.last_questions.get("questions") or []
    if not qs:
        raise HTTPException(400, "还没有题目：请先打开作业详情页并点“提取当前页题目”")
    try:
        job_id = S.jobs.start(qs, context=t.context, title=t.title, mode=t.mode)
    except Exception as e:
        raise HTTPException(400, str(e))
    log(f"任务已创建：{job_id}（{len(qs)} 题）")
    return {"ok": True, "job_id": job_id, "total": len(qs)}


@app.get("/api/task/history")
async def api_task_history(limit: int = 20):
    return {"items": S.jobs.history(limit)}


@app.get("/api/task/{job_id}")
async def api_task_status(job_id: str):
    st = S.jobs.status(job_id)
    if not st:
        raise HTTPException(404, "任务不存在")
    return st


@app.post("/api/task/{job_id}/{action}")
async def api_task_action(job_id: str, action: str):
    try:
        if action == "pause":
            S.jobs.pause(job_id)
        elif action == "resume":
            S.jobs.resume(job_id)
        elif action == "cancel":
            S.jobs.cancel(job_id)
        elif action == "confirm_all":
            n = S.jobs.confirm_all(job_id)
            log(f"任务 {job_id} 批量确认 {n} 题")
            return {"ok": True, "confirmed": n}
        else:
            raise HTTPException(400, f"未知操作 {action}")
    except ValueError as e:
        raise HTTPException(400, str(e))
    log(f"任务 {job_id}：{action}")
    return {"ok": True, "action": action}


class ItemUpdateIn(BaseModel):
    index: int
    answer: str | None = None
    status: str | None = None


@app.post("/api/task/{job_id}/item")
async def api_task_item(job_id: str, body: ItemUpdateIn):
    try:
        item = S.jobs.update_item(job_id, body.index, body.answer, body.status)
    except ValueError as e:
        raise HTTPException(400, str(e))
    log(f"任务 {job_id}：更新第 {body.index} 题答案")
    return {"ok": True, "item": item}


class RetryIn(BaseModel):
    index: int


@app.post("/api/task/{job_id}/retry")
async def api_task_retry(job_id: str, body: RetryIn):
    try:
        item = await S.jobs.retry_item(job_id, body.index)
    except Exception as e:
        raise HTTPException(400, str(e))
    log(f"任务 {job_id}：重新分析第 {body.index} 题")
    return {"ok": True, "item": item}


@app.get("/api/answer_check")
async def api_answer_check(job_id: str):
    from ai.answer_check import summarize
    items = DB.get_job_items(S.conn, job_id)
    payload = [{"index": i["idx"], "type": i["qtype"], "stem": i["stem"],
                "options": i["options"], "suggestion": i["answer"],
                "confidence": i["confidence"]} for i in items]
    return summarize(payload)


# ---------- 课程资料 ----------
class MaterialIn(BaseModel):
    path: str
    recursive: bool = False


@app.post("/api/materials/import")
async def api_material_import(m: MaterialIn):
    from materials.store import SUPPORTED, chunk_text, extract_text

    p = Path(m.path).expanduser()
    if not p.exists():
        raise HTTPException(400, f"路径不存在：{p}")
    files = []
    if p.is_dir():
        pattern = "**/*" if m.recursive else "*"
        files = [f for f in p.glob(pattern) if f.is_file() and f.suffix.lower() in SUPPORTED]
    elif p.suffix.lower() in SUPPORTED:
        files = [p]
    else:
        raise HTTPException(400, f"不支持的文件类型：{p.suffix}（支持 pdf/docx/pptx/txt/md）")

    ok, failed = [], []
    for f in files[:100]:
        try:
            text = extract_text(f)
            chunks = chunk_text(text)
            if not chunks:
                failed.append({"file": f.name, "error": "没有抽取到文本（可能是扫描版 PDF，或文件内容过少）"})
                continue
            mid = DB.add_material(S.conn, f.name, str(f), chunks)
            ok.append({"id": mid, "file": f.name, "chunks": len(chunks), "chars": sum(len(c) for c in chunks)})
        except Exception as e:
            failed.append({"file": f.name, "error": str(e)[:160]})
    log(f"导入资料 {len(ok)} 个，失败 {len(failed)} 个")
    return {"imported": ok, "failed": failed, "count": len(ok)}


@app.get("/api/materials")
async def api_materials():
    return {"items": DB.list_materials(S.conn),
            "chunks": len(DB.all_material_chunks(S.conn))}


@app.delete("/api/materials/{material_id}")
async def api_material_delete(material_id: int):
    if not DB.delete_material(S.conn, material_id):
        raise HTTPException(404, "资料不存在")
    log(f"删除资料 {material_id}")
    return {"ok": True}


# ---------- 页面定位（只高亮，不改页面）----------
class LocateIn(BaseModel):
    index: int
    job_id: str = ""


@app.post("/api/locate")
async def api_locate(body: LocateIn):
    from chaoxing.locate import locate_question

    stem = ""
    if body.job_id:
        items = DB.get_job_items(S.conn, body.job_id)
        target = next((i for i in items if i["idx"] == body.index), None)
        if not target:
            raise HTTPException(404, f"任务里没有第 {body.index} 题")
        stem = target["stem"]
    else:
        qs = S.last_questions.get("questions") or []
        target = next((q for q in qs if q.get("index") == body.index), None)
        if not target:
            raise HTTPException(404, f"当前题目列表里没有第 {body.index} 题")
        stem = target.get("stem", "")
    try:
        r = await locate_question(S.controller, stem, mark=str(body.index))
    except BrowserError as e:
        raise HTTPException(400, str(e))
    log(f"定位第 {body.index} 题：{'成功' if r.get('found') else r.get('reason', '未找到')}")
    return r


# ---------- 智能复制 / 防错检查 ----------
@app.get("/api/task/{job_id}/export")
async def api_task_export(job_id: str, mode: str = "all", qtype: str = "",
                          format: str = "plain", header: str = ""):
    from task.export import export_items

    items = DB.get_job_items(S.conn, job_id)
    if not items:
        raise HTTPException(404, "任务不存在或没有题目")
    try:
        return export_items(items, mode=mode, qtype=qtype, fmt=format, header=header)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/task/{job_id}/precheck")
async def api_task_precheck(job_id: str, index: int):
    from task.export import precheck

    items = DB.get_job_items(S.conn, job_id)
    target = next((i for i in items if i["idx"] == index), None)
    if not target:
        raise HTTPException(404, f"没有第 {index} 题")
    return precheck(target)


@app.get("/api/task/{job_id}/summary")
async def api_task_summary(job_id: str):
    from task.export import precheck, type_summary

    items = DB.get_job_items(S.conn, job_id)
    if not items:
        raise HTTPException(404, "任务不存在或没有题目")
    conflicts = [i["idx"] for i in items if precheck(i)["conflict"]]
    warning = [i["idx"] for i in items if precheck(i)["warnings"]]
    return {
        "total": len(items),
        "types": type_summary(items),
        "confirmed": sum(1 for i in items if i["status"] == "confirmed"),
        "with_answer": sum(1 for i in items if (i["answer"] or "").strip()),
        "conflicts": conflicts,
        "warnings": warning,
        "healthy": len(conflicts) == 0,
    }


# ---------- 错题本 ----------
class MistakeIn(BaseModel):
    job_id: str
    index: int
    my_answer: str = ""
    note: str = ""


@app.post("/api/mistakes")
async def api_mistake_add(m: MistakeIn):
    items = DB.get_job_items(S.conn, m.job_id)
    target = next((i for i in items if i["idx"] == m.index), None)
    if not target:
        raise HTTPException(404, f"任务里没有第 {m.index} 题")
    mid = DB.add_mistake(S.conn, m.job_id, m.index, target["qtype"], target["stem"],
                         m.my_answer, target["answer"], target["verify_note"] or "", m.note)
    log(f"加入错题本：第 {m.index} 题（{target['qtype']}）")
    return {"ok": True, "id": mid}


@app.get("/api/mistakes")
async def api_mistakes(limit: int = 200):
    return {"items": DB.list_mistakes(S.conn, limit), "stats": DB.mistake_stats(S.conn)}


@app.delete("/api/mistakes/{mistake_id}")
async def api_mistake_delete(mistake_id: int):
    if not DB.delete_mistake(S.conn, mistake_id):
        raise HTTPException(404, "错题不存在")
    return {"ok": True}


@app.get("/api/mistakes/stats")
async def api_mistake_stats():
    return DB.mistake_stats(S.conn)


# ---------- 双模式：练习题全自动（仅限白名单/本机页面）----------
@app.get("/practice", response_class=HTMLResponse)
async def practice_page():
    from practice.page import build_page

    return HTMLResponse(build_page())


@app.get("/api/mode")
async def api_mode():
    from practice import guard

    url = ""
    connected = await S.controller.connected()
    if connected:
        try:
            url = (await S.controller.page()).url
        except Exception:
            url = ""
    gate = guard.check_target(url, S.settings.practice_allowlist) if url else {
        "ok": False, "level": "deny", "host": "", "reason": "浏览器未连接"}
    return {
        "allowlist": S.settings.practice_allowlist,
        "current_url": url,
        "practice_allowed": bool(gate["ok"]),
        "gate": gate,
        "modes": {
            "assist": "正式作业辅助：只读提取 + AI 分析 + 复制 + 定位，不自动填写",
            "practice": "练习题全自动：自动填写 + 自动核对（仅限本机/白名单页面）",
        },
    }


class PracticeFillIn(BaseModel):
    job_id: str = ""


@app.post("/api/practice/fill")
async def api_practice_fill(body: PracticeFillIn):
    from practice.filler import fill_and_check

    if not body.job_id:
        raise HTTPException(400, "请先创建任务（一键分析）再执行自动填写")
    items = DB.get_job_items(S.conn, body.job_id)
    if not items:
        raise HTTPException(404, "任务不存在或没有题目")
    payload = [{"index": i["idx"], "type": i["qtype"], "stem": i["stem"],
                "answer": i["answer"] or ""} for i in items]
    try:
        result = await fill_and_check(S.controller, payload, S.settings.practice_allowlist)
    except PermissionError as e:
        log(f"自动填写被拒绝：{e}", "error")
        raise HTTPException(403, str(e))
    except BrowserError as e:
        raise HTTPException(400, str(e))
    log(f"练习题自动填写：写入 {result['written']}/{result['total']}，核对一致 {result['matched']}")
    return result


@app.get("/api/task/{job_id}/report")
async def api_task_report(job_id: str, format: str = "txt", detail: bool = False, title: str = ""):
    """答案总表导出：txt / md / csv，可选详细版。"""
    from task.report import build

    items = DB.get_job_items(S.conn, job_id)
    if not items:
        raise HTTPException(404, "任务不存在或没有题目")
    out = build(items, fmt=format, detail=detail, title=title)
    return Response(content=out["text"].encode("utf-8"), media_type=out["mime"],
                    headers={"Content-Disposition": f'attachment; filename="{out["filename"]}"'})


@app.get("/api/task/{job_id}/report_preview")
async def api_task_report_preview(job_id: str, detail: bool = False):
    """在页面上预览答案总表（不下载）。"""
    from task.report import build

    items = DB.get_job_items(S.conn, job_id)
    if not items:
        raise HTTPException(404, "任务不存在或没有题目")
    return build(items, fmt="md" if detail else "txt", detail=detail)


# ---------- 一键处理整份作业 ----------
class QuickIn(BaseModel):
    assignment_href: str = ""
    course: str = ""
    title: str = ""
    mode: str = "assist"


@app.post("/api/task/quick")
async def api_task_quick(q: QuickIn):
    """一键处理整份作业：打开作业页 → 提取题目 → 启动分析任务。

    只做读取与整理，不填写、不提交。
    """
    try:
        if q.assignment_href:
            await S.adapter.open_assignment(q.assignment_href)
        payload = await S.adapter.extract_questions()
        qs = payload.get("questions") or []
        if not qs:
            raise HTTPException(400, f"没有提取到题目（页面类型 {payload.get('page_kind')}）；"
                                     "请先手动打开作业详情页并确认已登录")
        S.last_questions = payload
        S.adapter.save_json(payload)
        job_id = S.jobs.start(qs, context=q.course or q.title, title=q.title, mode=q.mode)
        log(f"一键处理整份作业：{len(qs)} 题，job={job_id}")
        return {"ok": True, "job_id": job_id, "total": len(qs),
                "expected": payload.get("expected"), "match": payload.get("match"),
                "page_kind": payload.get("page_kind")}
    except BrowserError as e:
        raise HTTPException(400, str(e))


# ---------- 设置 ----------
class SettingsIn(BaseModel):
    ai_base_url: str | None = None
    ai_model: str | None = None
    ai_api_key: str | None = None
    ai_temperature: float | None = None
    cdp_url: str | None = None
    start_url: str | None = None
    edge_user_data_dir: str | None = None


@app.get("/api/settings")
async def api_settings():
    return public_settings(S.settings)


@app.post("/api/settings")
async def api_settings_save(s: SettingsIn):
    st = S.settings
    for k, v in s.model_dump(exclude_none=True).items():
        setattr(st, k, v)
    save_settings(st)
    S.reload_settings()
    log("设置已保存并热加载")
    return public_settings(S.settings)


@app.get("/api/health")
async def api_health():
    return {"ok": True, "service": "StudyMate", "version": app.version}
