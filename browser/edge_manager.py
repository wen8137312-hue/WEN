"""Edge 进程管理：检测安装/运行状态，带调试端口启动，等待 CDP 就绪。"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge() -> str | None:
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    found = shutil.which("msedge")
    return found


def is_running() -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq msedge.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
        ).stdout
        return "msedge.exe" in out.lower()
    except Exception:
        return False


def port_open(port: int = 9222, host: str = "127.0.0.1", timeout: float = 1.0) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def cdp_version(cdp_url: str = "http://127.0.0.1:9222", timeout: float = 2.0) -> dict | None:
    """读取 CDP 版本信息。

    注意：必须绕过系统代理 —— 代理开启时 urllib 会把 127.0.0.1 的请求也转发出去，
    导致明明连上了却报“CDP 无响应”。
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(cdp_url.rstrip("/") + "/json/version", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return None


def launch_debug_edge(profile_dir: str, port: int = 9222, url: str = "about:blank") -> dict:
    """用独立用户目录启动带调试端口的 Edge。

    注意：如果 Edge 已经以普通方式运行，用同一个用户目录再启动会失败，
    因此这里固定使用项目内的独立 profile 目录，不影响用户日常浏览。
    """
    exe = find_edge()
    if not exe:
        return {"ok": False, "error": "未找到 msedge.exe，请确认已安装 Microsoft Edge"}
    Path(profile_dir).mkdir(parents=True, exist_ok=True)
    if port_open(port):
        ver = cdp_version(f"http://127.0.0.1:{port}")
        return {"ok": True, "already": True, "endpoint": f"http://127.0.0.1:{port}",
                "version": (ver or {}).get("Browser", ""), "exe": exe}
    args = [
        exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=msEdgeSidebarV2",
        url,
    ]
    try:
        subprocess.Popen(args, close_fds=True)
    except Exception as e:  # pragma: no cover
        return {"ok": False, "error": f"启动失败: {e}"}
    deadline = time.time() + 20
    while time.time() < deadline:
        if port_open(port):
            ver = cdp_version(f"http://127.0.0.1:{port}") or {}
            return {"ok": True, "already": False, "endpoint": f"http://127.0.0.1:{port}",
                    "version": ver.get("Browser", ""), "exe": exe}
        time.sleep(0.5)
    return {"ok": False, "error": "等待调试端口超时（可能被安全软件拦截）", "exe": exe}


def status(port: int = 9222, profile_dir: str = "") -> dict:
    exe = find_edge()
    running = is_running()
    cdpon = port_open(port)
    ver = cdp_version(f"http://127.0.0.1:{port}") if cdpon else None
    tips = []
    if not exe:
        tips.append("未检测到 Microsoft Edge，请先安装。")
    if not cdpon:
        tips.append(f"调试端口 {port} 未开启：请点击“启动调试浏览器”，或用命令行带 --remote-debugging-port={port} 启动 Edge。")
    if cdpon and not ver:
        tips.append("端口已开但 CDP 无响应，稍等几秒或重启 Edge。")
    return {
        "edge_found": bool(exe),
        "edge_path": exe or "",
        "edge_running": running,
        "cdp_port": port,
        "cdp_open": cdpon,
        "browser_version": (ver or {}).get("Browser", ""),
        "profile_dir": profile_dir,
        "tips": tips,
    }
