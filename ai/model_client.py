"""AI 客户端：OpenAI 兼容协议（DeepSeek / 任意兼容端点）。"""
from __future__ import annotations

import json
from typing import Any

import httpx

from config.settings import Settings


class AIError(RuntimeError):
    pass


class ModelClient:
    def __init__(self, st: Settings) -> None:
        self.base_url = (st.ai_base_url or "").rstrip("/")
        self.model = st.ai_model
        self.api_key = st.ai_api_key
        self.temperature = st.ai_temperature
        self.timeout = st.ai_timeout

    @property
    def ready(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    async def chat(self, messages: list[dict[str, str]], temperature: float | None = None,
                   max_tokens: int = 2048) -> str:
        if not self.ready:
            raise AIError("未配置 API Key：请设置环境变量 DEEPSEEK_API_KEY 或在设置页填写。")
        url = f"{self.base_url}/v1/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as cli:
                r = await cli.post(url, headers=headers, json=payload)
        except Exception as e:
            raise AIError(f"请求失败：{e}") from e
        if r.status_code >= 400:
            raise AIError(f"接口返回 {r.status_code}: {r.text[:300]}")
        try:
            data = r.json()
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            raise AIError(f"响应解析失败：{e}; 原始内容 {r.text[:200]}") from e


def extract_json(text: str) -> Any:
    """从模型输出里抠出 JSON（容忍 ```json 包裹和前后废话）。"""
    if not text:
        raise ValueError("空响应")
    s = text.strip()
    if s.startswith("```"):
        s = s.split("```", 2)[1]
        if s.lower().startswith("json"):
            s = s[4:]
    s = s.strip("` \n")
    try:
        return json.loads(s)
    except Exception:
        pass
    start = min([i for i in (s.find("["), s.find("{")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("响应中找不到 JSON")
    depth = 0
    opener = s[start]
    closer = "]" if opener == "[" else "}"
    for i in range(start, len(s)):
        if s[i] == opener:
            depth += 1
        elif s[i] == closer:
            depth -= 1
            if depth == 0:
                return json.loads(s[start:i + 1])
    raise ValueError("JSON 不完整")
