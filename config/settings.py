"""全局配置：读写 config/settings.json，密钥优先取环境变量。"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
DATA_DIR = BASE_DIR / "data"
DB_FILE = DATA_DIR / "studymate.db"
ENV_FILE = BASE_DIR / ".env"


def load_env_file(path: Path = ENV_FILE) -> int:
    """读取项目根目录的 .env（不覆盖已有环境变量）。返回加载的条目数。

    只支持 KEY=VALUE 与 # 注释，避免引入额外依赖。
    """
    if not path.exists():
        return 0
    n = 0
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
                n += 1
    except Exception:
        return n
    return n


load_env_file()


@dataclass
class Settings:
    # 浏览器
    cdp_url: str = "http://127.0.0.1:9222"
    edge_user_data_dir: str = str(BASE_DIR / "edge_profile")
    start_url: str = "https://mooc1.chaoxing.com/"

    # AI 模型（OpenAI 兼容协议，DeepSeek 默认）
    ai_base_url: str = "https://api.deepseek.com"
    ai_model: str = "deepseek-chat"
    ai_api_key: str = ""          # 建议用环境变量 DEEPSEEK_API_KEY
    ai_temperature: float = 0.2
    ai_timeout: int = 60

    # 服务
    web_host: str = "127.0.0.1"
    web_port: int = 8760

    # 采集
    max_elements: int = 400
    screenshot_quality: int = 70

    # 模式 B（练习题全自动）白名单：只有这些域名允许自动填写。
    # 学习通域名在 practice/guard.py 中硬拦截，不在此列也无法放行。
    practice_allowlist: list = field(default_factory=list)

    extra: dict = field(default_factory=dict)


def _env_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""


def load_settings() -> Settings:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if SETTINGS_FILE.exists():
        try:
            raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            raw = {}
    else:
        raw = {}
    known = {f for f in Settings.__dataclass_fields__ if f != "extra"}
    data = {k: v for k, v in raw.items() if k in known}
    st = Settings(**data)
    if not st.ai_api_key:
        st.ai_api_key = _env_key()
    return st


def save_settings(st: Settings) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    payload = asdict(st)
    # 不把密钥写盘（除非用户显式填了且没有环境变量）
    if os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY"):
        payload["ai_api_key"] = ""
    SETTINGS_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def public_settings(st: Settings) -> dict:
    d = asdict(st)
    d["ai_api_key"] = "***" if st.ai_api_key else ""
    d["has_api_key"] = bool(st.ai_api_key)
    return d
