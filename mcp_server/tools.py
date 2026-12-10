"""MCP 工具实现：每个工具都调用真实模块，统一返回 {ok, tool, data|error}。

参数校验集中在这里，任何工具收到非法参数都会返回明确错误，而不是抛到底层。
"""
from __future__ import annotations

from typing import Any

from ai.answer_analyzer import AnswerAnalyzer
from ai.model_client import ModelClient
from browser import edge_manager
from browser.browser_controller import BrowserController, BrowserError
from chaoxing.adapter import ChaoxingAdapter
from config.settings import load_settings
from database import db as DB

_ctx: dict[str, Any] = {}


class ToolError(ValueError):
    """工具层的参数/状态错误。"""


def ctx() -> dict[str, Any]:
    if not _ctx:
        st = load_settings()
        ctrl = BrowserController(st.cdp_url)
        _ctx["settings"] = st
        _ctx["controller"] = ctrl
        _ctx["adapter"] = ChaoxingAdapter(ctrl)
        _ctx["client"] = ModelClient(st)
        _ctx["analyzer"] = AnswerAnalyzer(_ctx["client"])
        _ctx["conn"] = DB.connect()
        _ctx["questions"] = []
    return _ctx


TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_status",
        "description": "查看 Edge 是否安装/运行、调试端口是否开放、面板是否已连接、当前有哪些标签页。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "browser_get_page",
        "description": "读取当前页面：标题、URL、正文、可交互元素（按钮/链接/输入框）。会先等待动态内容就绪。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_elements": {"type": "integer", "minimum": 10, "maximum": 2000, "default": 400},
                "wait": {"type": "boolean", "default": True, "description": "是否等待网络空闲"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "browser_screenshot",
        "description": "截取当前视口截图，返回 base64(JPEG)。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "browser_click",
        "description": "点击页面元素（CSS 选择器）。选择器不存在时返回错误，不会静默成功。",
        "inputSchema": {
            "type": "object",
            "properties": {"selector": {"type": "string", "minLength": 1},
                           "timeout_ms": {"type": "integer", "minimum": 1000, "maximum": 60000, "default": 10000}},
            "required": ["selector"],
            "additionalProperties": False,
        },
    },
    {
        "name": "browser_scroll",
        "description": "滚动页面，dy 为正向下。",
        "inputSchema": {
            "type": "object",
            "properties": {"dy": {"type": "integer", "minimum": -20000, "maximum": 20000, "default": 800},
                           "selector": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "chaoxing_get_courses",
        "description": "打开学习通课程列表并解析课程名称与链接。未登录时返回 need_login 提示。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "chaoxing_get_assignments",
        "description": "解析作业列表（名称、状态、截止时间、链接）。",
        "inputSchema": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "chaoxing_get_assignment_detail",
        "description": "打开指定作业详情页。",
        "inputSchema": {
            "type": "object",
            "properties": {"href": {"type": "string", "minLength": 1}},
            "required": ["href"],
            "additionalProperties": False,
        },
    },
    {
        "name": "chaoxing_extract_questions",
        "description": "从当前作业详情页提取题目（含 iframe），并保存 JSON 与数据库。返回提取数与页面“共 N 题”的对比。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "ai_analyze_questions",
        "description": "把已提取的题目交给 AI，返回考点、思路、参考结论与置信度（学习辅助，需人工复核）。",
        "inputSchema": {
            "type": "object",
            "properties": {"context": {"type": "string"}},
            "additionalProperties": False,
        },
    },
]

TOOL_NAMES = [t["name"] for t in TOOLS]


def _require(args: dict, key: str) -> str:
    v = args.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ToolError(f"参数 {key} 必填且必须是非空字符串")
    return v.strip()


async def _dispatch(name: str, args: dict[str, Any]) -> dict[str, Any]:
    c = ctx()
    st = c["settings"]
    ctrl: BrowserController = c["controller"]
    adapter: ChaoxingAdapter = c["adapter"]

    if name == "browser_status":
        tabs = []
        status = edge_manager.status(9222, st.edge_user_data_dir)
        connected = await ctrl.connected()
        if connected:
            try:
                tabs = await ctrl.tabs()
            except Exception as e:
                status["tabs_error"] = str(e)
        return {"edge": status, "connected": connected, "tabs": tabs}

    if name == "browser_get_page":
        if args.get("wait", True):
            await ctrl.wait_ready()
        snap = await ctrl.snapshot(int(args.get("max_elements", 400)))
        return {"title": snap["title"], "url": snap["url"],
                "text": snap["text"][:4000], "elements": snap["elements"],
                "elementCount": snap["elementCount"]}

    if name == "browser_screenshot":
        return {"image_base64": await ctrl.screenshot_b64(st.screenshot_quality), "mime": "image/jpeg"}

    if name == "browser_click":
        return await ctrl.click(_require(args, "selector"), int(args.get("timeout_ms", 10000)))

    if name == "browser_scroll":
        dy = int(args.get("dy", 800))
        if not -20000 <= dy <= 20000:
            raise ToolError("dy 超出范围（-20000 ~ 20000）")
        return await ctrl.scroll(dy, args.get("selector"))

    if name == "chaoxing_get_courses":
        courses = await adapter.get_courses(True)
        state = await adapter.page_state()
        for x in courses:
            DB.upsert_course(c["conn"], x["title"], x.get("href", ""), x.get("teacher", ""))
        if not courses:
            return {"count": 0, "courses": [], "need_login": state["need_login"], "hint": state["hint"]}
        return {"count": len(courses), "courses": courses}

    if name == "chaoxing_get_assignments":
        items = await adapter.get_assignments(args.get("url"))
        for x in items:
            DB.upsert_assignment(c["conn"], None, x["title"], x.get("status", ""), x.get("due", ""), x.get("href", ""))
        return {"count": len(items), "items": items}

    if name == "chaoxing_get_assignment_detail":
        href = _require(args, "href")
        return await adapter.open_assignment(href)

    if name == "chaoxing_extract_questions":
        payload = await adapter.extract_questions()
        path = adapter.save_json(payload)
        c["questions"] = payload.get("questions", [])
        qid = DB.upsert_assignment(c["conn"], None, payload.get("title") or "未命名作业", "", "", payload.get("url", ""))
        DB.save_questions(c["conn"], qid, c["questions"])
        return {"count": len(c["questions"]), "expected": payload.get("expected"),
                "match": payload.get("match"), "json_path": path,
                "page_kind": payload.get("page_kind"), "reason": payload.get("reason"),
                "sources": payload.get("sources"), "questions": c["questions"],
                "debug": adapter.debug[-10:]}

    if name == "ai_analyze_questions":
        qs = c["questions"]
        if not qs:
            raise ToolError("还没有题目：请先调用 chaoxing_extract_questions")
        result = await c["analyzer"].analyze(qs, args.get("context", ""))
        for it in result["items"]:
            DB.save_analysis(c["conn"], None, result["model"], it["reasoning"],
                             it["suggestion"], it["confidence"], it["note"])
        return result

    raise ToolError(f"未知工具：{name}")


async def call_tool(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """统一入口：返回 {ok, tool, data|error}。"""
    if name not in TOOL_NAMES:
        return {"ok": False, "tool": name,
                "error": {"type": "UnknownTool", "message": f"未知工具：{name}",
                          "available": TOOL_NAMES}}
    try:
        data = await _dispatch(name, args or {})
        return {"ok": True, "tool": name, "data": data}
    except (ToolError, BrowserError) as e:
        return {"ok": False, "tool": name, "error": {"type": type(e).__name__, "message": str(e)}}
    except Exception as e:  # 兜底，避免把异常抛给客户端
        return {"ok": False, "tool": name, "error": {"type": type(e).__name__, "message": str(e)[:400]}}
