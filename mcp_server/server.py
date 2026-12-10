"""极简 MCP Server（stdio + JSON-RPC 2.0）。

Windows 兼容说明：
    asyncio 的 ProactorEventLoop 不支持 connect_read_pipe(sys.stdin)，
    因此这里用「后台线程阻塞读 stdin + 主线程跑 asyncio 事件循环」的方式，
    通过 asyncio.Queue + call_soon_threadsafe 把消息送进循环。

协议：initialize / notifications/initialized / tools/list / tools/call / ping / shutdown
"""
from __future__ import annotations

import asyncio
import json
import sys
import threading
from typing import Any

from mcp_server.tools import TOOLS, call_tool

SERVER_INFO = {"name": "studymate", "version": "0.1.0"}
PROTOCOL_VERSION = "2024-11-05"


def _emit(obj: dict[str, Any]) -> None:
    try:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception:
        pass


def _result(req_id: Any, result: Any) -> None:
    _emit({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id: Any, code: int, message: str) -> None:
    _emit({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})


async def handle(msg: dict) -> bool:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        _result(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        })
        return True

    if method in ("notifications/initialized", "notifications/cancelled"):
        return True

    if method == "ping":
        _result(req_id, {})
        return True

    if method == "tools/list":
        _result(req_id, {"tools": TOOLS})
        return True

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            data = await call_tool(name, args)
            is_err = not bool(data.get("ok", True))
            _result(req_id, {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                             "isError": is_err})
        except Exception as e:  # 最后一道防线
            _result(req_id, {"content": [{"type": "text", "text": "%s: %s" % (type(e).__name__, e)}],
                             "isError": True})
        return True

    if method == "shutdown":
        _result(req_id, {})
        return False

    if req_id is not None:
        _error(req_id, -32601, "未知方法：%s" % method)
    return True


def serve() -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    queue: asyncio.Queue = asyncio.Queue()

    def reader() -> None:
        try:
            for raw in sys.stdin:
                loop.call_soon_threadsafe(queue.put_nowait, raw)
        except Exception:
            pass
        loop.call_soon_threadsafe(queue.put_nowait, None)

    threading.Thread(target=reader, daemon=True).start()

    async def main() -> None:
        while True:
            raw = await queue.get()
            if raw is None:
                break
            line = (raw or "").strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:
                _error(None, -32700, "JSON 解析失败")
                continue
            if not await handle(msg):
                break

    try:
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        pass
    finally:
        try:
            loop.close()
        except Exception:
            pass


if __name__ == "__main__":
    serve()
