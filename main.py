"""StudyMate 入口。

用法：
    python main.py setup    # 首次配置自检（Python/依赖/Edge/密钥/数据库）
    python main.py web      # 启动本地控制面板（默认，会自动打开浏览器）
    python main.py edge     # 以调试模式启动 Edge
    python main.py mcp      # 以 MCP Server 方式运行（供其他 AI 助手调用）

参数：
    --host / --port        覆盖面板监听地址
    --no-browser           启动面板后不自动打开浏览器
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading
import time
import webbrowser

from config.settings import load_settings


def _port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def _open_when_ready(url: str, port: int, wait: float = 20.0) -> None:
    """等端口起来后自动打开浏览器（后台线程，不阻塞服务）。"""
    def _run() -> None:
        deadline = time.time() + wait
        while time.time() < deadline:
            if _port_open(port):
                time.sleep(0.8)
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
                return
            time.sleep(0.4)

    threading.Thread(target=_run, daemon=True).start()


def run_web(host: str | None = None, port: int | None = None, open_browser: bool = True) -> None:
    import uvicorn

    st = load_settings()
    host = host or st.web_host
    port = port or st.web_port
    url = f"http://{host}:{port}"
    if _port_open(port):
        print(f"[提示] 端口 {port} 已在监听，可能已有一个 StudyMate 在运行：{url}")
        if open_browser:
            webbrowser.open(url)
        return
    print(f"StudyMate 控制面板：{url}")
    print("按 Ctrl+C 停止服务（或运行 stop.bat）")
    if open_browser:
        _open_when_ready(url, port)
    uvicorn.run("web.app:app", host=host, port=port, reload=False, log_level="info")


def run_edge() -> None:
    from browser import edge_manager

    st = load_settings()
    r = edge_manager.launch_debug_edge(st.edge_user_data_dir, 9222, st.start_url)
    print(r)
    if not r.get("ok"):
        sys.exit(1)
    print("\n浏览器已启动。请在弹出的窗口里手动登录学习通，然后运行 start.bat。")


def run_setup() -> None:
    from scripts import setup_check

    sys.exit(setup_check.main())


def run_mcp() -> None:
    from mcp_server.server import serve

    serve()


def main() -> None:
    ap = argparse.ArgumentParser(description="StudyMate 学习通本地学习辅助工具")
    ap.add_argument("command", nargs="?", default="web", choices=["web", "edge", "mcp", "setup"])
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--no-browser", action="store_true", help="启动面板后不自动打开浏览器")
    a = ap.parse_args()

    if a.command == "web":
        run_web(a.host, a.port, open_browser=not a.no_browser)
    elif a.command == "edge":
        run_edge()
    elif a.command == "setup":
        run_setup()
    else:
        run_mcp()


if __name__ == "__main__":
    main()
