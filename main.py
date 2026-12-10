"""StudyMate 入口。

用法：
    python main.py web      # 启动本地控制面板（默认）
    python main.py edge     # 启动带调试端口的 Edge
    python main.py mcp      # 以 MCP Server 方式运行（供其他 AI 助手调用）
"""
from __future__ import annotations

import argparse
import sys

from config.settings import load_settings


def run_web(host: str | None = None, port: int | None = None) -> None:
    import uvicorn
    st = load_settings()
    uvicorn.run(
        "web.app:app",
        host=host or st.web_host,
        port=port or st.web_port,
        reload=False,
        log_level="info",
    )


def run_edge() -> None:
    from browser import edge_manager
    st = load_settings()
    r = edge_manager.launch_debug_edge(st.edge_user_data_dir, 9222, st.start_url)
    print(r)
    if not r.get("ok"):
        sys.exit(1)


def run_mcp() -> None:
    from mcp_server.server import serve
    serve()


def main() -> None:
    ap = argparse.ArgumentParser(description="StudyMate")
    ap.add_argument("command", nargs="?", default="web", choices=["web", "edge", "mcp"])
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    a = ap.parse_args()
    if a.command == "web":
        run_web(a.host, a.port)
    elif a.command == "edge":
        run_edge()
    else:
        run_mcp()


if __name__ == "__main__":
    main()
