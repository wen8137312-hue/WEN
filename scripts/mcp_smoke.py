# -*- coding: utf-8 -*-
"""MCP 端到端冒烟测试：启动子进程，走 stdio 完成握手、列工具、调工具。"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def send(p, obj):
    p.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    p.stdin.flush()


def readline(p, timeout=25):
    start = time.time()
    while time.time() - start < timeout:
        line = p.stdout.readline()
        if line:
            return json.loads(line.decode("utf-8", "ignore"))
        time.sleep(0.05)
    raise TimeoutError("等待响应超时")


def call(p, rid, name, args=None):
    send(p, {"jsonrpc": "2.0", "id": rid, "method": "tools/call",
             "params": {"name": name, "arguments": args or {}}})
    r = readline(p)
    env = json.loads(r["result"]["content"][0]["text"])
    return env, r["result"]["isError"]


def main():
    p = subprocess.Popen(
        [sys.executable, "-u", "main.py", "mcp"],
        cwd=str(ROOT),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        send(p, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        r1 = readline(p)
        assert r1["result"]["serverInfo"]["name"] == "studymate", r1
        print("[OK] initialize ->", r1["result"]["serverInfo"])

        send(p, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        send(p, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        r2 = readline(p)
        tools = [t["name"] for t in r2["result"]["tools"]]
        assert len(tools) == 10, tools
        print("[OK] tools/list ->", ", ".join(tools))

        env, is_err = call(p, 3, "browser_status")
        assert env["ok"] is True and not is_err, env
        d = env["data"]
        print("[OK] browser_status -> edge_found=%s connected=%s tabs=%d" %
              (d["edge"]["edge_found"], d["connected"], len(d.get("tabs", []))))

        env, is_err = call(p, 4, "browser_get_page", {"max_elements": 10, "wait": False})
        if env["ok"]:
            d = env["data"]
            print("[OK] browser_get_page -> title=%r elements=%d" % (d["title"], len(d["elements"])))
        else:
            print("[注意] browser_get_page 返回错误（未连接时属正常）:", env["error"]["message"][:80])

        env, is_err = call(p, 5, "browser_click", {"selector": ""})
        assert env["ok"] is False and is_err, env
        print("[OK] 空选择器被拒绝 ->", env["error"]["message"][:60])

        env, is_err = call(p, 6, "no_such_tool")
        assert env["ok"] is False
        print("[OK] 未知工具被拒绝 ->", env["error"]["message"][:60])

        send(p, {"jsonrpc": "2.0", "id": 7, "method": "shutdown"})
        readline(p)
        print("[OK] shutdown")
    finally:
        p.terminate()
        try:
            p.wait(timeout=5)
        except Exception:
            p.kill()


if __name__ == "__main__":
    main()
