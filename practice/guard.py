"""模式 B 的安全闸门：判断当前页面是否允许自动填写。

硬规则（代码级，不可通过参数绕过）：
1. 任何 chaoxing.com 及其子域（学习通、超星、passport 登录页）一律禁止；
2. 只允许 127.0.0.1 / localhost / file:// 或用户在设置里显式加入白名单的 host；
3. 无法解析的 URL 一律禁止（fail-closed）。
"""
from __future__ import annotations

from urllib.parse import urlparse

# 学习通相关域名：任何子域都禁止自动填写
BLOCKED_SUFFIXES = (
    "chaoxing.com",
    "chaoxing.cn",
    "x.chaoxing.com",
    "mooc1.chaoxing.com",
    "mooc2.chaoxing.com",
    "passport2.chaoxing.com",
    "i.chaoxing.com",
    "edu.chaoxing.com",
)

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")


def host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def is_blocked(url: str) -> bool:
    host = host_of(url)
    if not host:
        return True
    return any(host == s or host.endswith("." + s) for s in BLOCKED_SUFFIXES)


def is_local(url: str) -> bool:
    if (url or "").startswith("file://"):
        return True
    return host_of(url) in LOCAL_HOSTS


def check_target(url: str, allowlist: list[str] | None = None) -> dict:
    """返回 {ok, reason, host, mode_hint}。"""
    host = host_of(url)
    if not host and not (url or "").startswith("file://"):
        return {"ok": False, "reason": "无法解析当前页面地址（可能不是普通网页）", "host": "", "level": "deny"}
    if is_blocked(url):
        return {"ok": False, "host": host, "level": "deny",
                "reason": "当前页面属于学习通域名，自动填写已被禁止；请改用「正式作业辅助」模式"}
    if is_local(url):
        return {"ok": True, "host": host, "level": "local", "reason": "本机练习页面，允许自动填写"}
    allow = {a.strip().lower() for a in (allowlist or []) if a.strip()}
    if host in allow:
        return {"ok": True, "host": host, "level": "allowlist", "reason": f"{host} 在用户白名单中，允许自动填写"}
    return {"ok": False, "host": host, "level": "deny",
            "reason": f"{host} 不在白名单中；如需自动填写，请在设置里把该域名加入练习白名单"}
