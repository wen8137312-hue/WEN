# -*- coding: utf-8 -*-
"""首次运行配置向导：检查 Python 依赖、Edge 环境、API Key、数据库，并给出修正建议。

用法：
    python scripts/setup_check.py          # 检查并打印清单
    python scripts/setup_check.py --fix-db # 顺带初始化数据库
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Windows 控制台默认 GBK，中文会乱码：强制 UTF-8 输出（Python 3.7+）
try:
    if (sys.stdout.encoding or "").lower().replace("-", "") not in ("utf8", "utf8mb4"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

OK = "[ OK ]"
WARN = "[WARN]"
FAIL = "[FAIL]"


def line(tag: str, title: str, detail: str = "") -> None:
    print(f"{tag} {title}" + (f" —— {detail}" if detail else ""))


def check_python() -> bool:
    v = sys.version_info
    good = v >= (3, 10)
    line(OK if good else FAIL, "Python 版本", f"{v.major}.{v.minor}.{v.micro}")
    return good


def check_deps() -> bool:
    need = ["playwright", "fastapi", "uvicorn", "httpx", "jinja2", "pydantic"]
    missing = []
    for m in need:
        try:
            __import__(m)
        except Exception:
            missing.append(m)
    if missing:
        line(FAIL, "Python 依赖", "缺少 " + ", ".join(missing) + "；请运行 install.bat")
        return False
    line(OK, "Python 依赖", "playwright / fastapi / uvicorn / httpx / jinja2 均已安装")
    return True


def check_edge() -> bool:
    from browser import edge_manager

    exe = edge_manager.find_edge()
    if not exe:
        line(FAIL, "Microsoft Edge", "未找到 msedge.exe，请先安装 Edge")
        return False
    line(OK, "Microsoft Edge", exe)
    running = edge_manager.is_running()
    cdp = edge_manager.port_open(9222)
    if cdp:
        line(OK, "调试端口 9222", "已开放（可以直接连接）")
    else:
        line(WARN, "调试端口 9222", "未开放；运行 start.bat 或 start_edge.bat 会以调试模式启动")
    if running and not cdp:
        line(WARN, "Edge 已在普通模式运行", "调试启动会使用独立 profile，不影响你日常浏览")
    return True


def check_env_file() -> None:
    env_path = ROOT / ".env"
    example = ROOT / ".env.example"
    if env_path.exists():
        line(OK, ".env 文件", "已存在（内容不会被打印）")
    elif example.exists():
        line(WARN, ".env 文件", "不存在；可复制 .env.example 为 .env 后填入密钥")
    else:
        line(WARN, ".env 文件", "不存在")


def check_api_key() -> bool:
    from config.settings import load_settings

    st = load_settings()
    if st.ai_api_key:
        masked = st.ai_api_key[:3] + "***" + st.ai_api_key[-2:] if len(st.ai_api_key) > 8 else "***"
        src = "环境变量/.env"
        line(OK, "AI 密钥", f"已配置（{masked}，来自 {src}），模型 {st.ai_model} @ {st.ai_base_url}")
        return True
    line(WARN, "AI 密钥", "未配置：AI 分析不可用；在 .env 写入 DEEPSEEK_API_KEY=sk-xxx 或使用面板设置页")
    return False


def check_db(fix: bool) -> bool:
    from config.settings import DB_FILE
    from database import db as DB

    try:
        conn = DB.connect()
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cur.fetchall()]
        conn.close()
        line(OK, "SQLite 数据库", f"{DB_FILE}（{len(tables)} 张表）")
        return True
    except Exception as e:
        if fix:
            try:
                DB.connect()
                line(OK, "SQLite 数据库", "已重新初始化")
                return True
            except Exception as e2:
                line(FAIL, "SQLite 数据库", f"初始化失败：{e2}")
                return False
        line(FAIL, "SQLite 数据库", f"{e}")
        return False


def check_port() -> None:
    from browser import edge_manager

    if edge_manager.port_open(8760):
        line(WARN, "面板端口 8760", "已被占用（可能已在运行，浏览器打开 http://127.0.0.1:8760）")
    else:
        line(OK, "面板端口 8760", "空闲")


def check_profile() -> None:
    from config.settings import load_settings

    st = load_settings()
    p = Path(st.edge_user_data_dir)
    if p.exists() and any(p.iterdir()):
        line(OK, "浏览器 profile", f"{p}（已存在，可能已登录过学习通）")
    else:
        line(WARN, "浏览器 profile", f"{p}（首次启动会自动创建，需要你手动登录学习通）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix-db", action="store_true")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出，供脚本调用")
    a = ap.parse_args()

    print("=" * 58)
    print(" StudyMate 环境自检")
    print("=" * 58)

    results = {}
    results["python"] = check_python()
    results["deps"] = check_deps()
    results["edge"] = check_edge()
    check_env_file()
    results["api_key"] = check_api_key()
    results["db"] = check_db(a.fix_db)
    check_port()
    check_profile()

    hard_fail = [k for k in ("python", "deps", "edge", "db") if not results[k]]
    print("-" * 58)
    if hard_fail:
        print(f"{FAIL} 有 {len(hard_fail)} 项必须解决：{', '.join(hard_fail)}")
        print("       解决办法见 README.md 的「安装」章节。")
        return 1
    if not results["api_key"]:
        print(f"{WARN} 环境可用，但 AI 分析需要密钥（不影响浏览器与题目提取）。")
    else:
        print(f"{OK} 环境完整，可以运行 start.bat")
    if a.json:
        print(json.dumps(results, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
