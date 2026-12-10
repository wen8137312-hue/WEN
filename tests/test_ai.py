"""AI 层测试：只测提示构造、JSON 抽取与结果规整，不发网络请求。"""
from __future__ import annotations

import pytest

from ai.answer_analyzer import build_messages, normalize
from ai.model_client import extract_json

QUESTIONS = [
    {"index": 1, "type": "单选题", "stem": "1+1=?", "options": [{"key": "A", "text": "2"}, {"key": "B", "text": "3"}]},
    {"index": 2, "type": "填空题", "stem": "光速约 ____ m/s", "options": []},
]


def test_build_messages_contains_questions():
    msgs = build_messages(QUESTIONS, "高数第一次作业")
    assert msgs[0]["role"] == "system"
    assert "JSON" in msgs[0]["content"]
    user = msgs[1]["content"]
    assert "1+1=?" in user
    assert "A. 2" in user
    assert "光速约" in user
    assert "高数第一次作业" in user


def test_extract_json_plain():
    assert extract_json('[{"index":1}]') == [{"index": 1}]


def test_extract_json_fenced():
    text = '好的，结果如下：\n```json\n{"items":[{"index":1,"confidence":0.9}]}\n```\n以上。'
    data = extract_json(text)
    assert data["items"][0]["confidence"] == 0.9


def test_extract_json_with_noise():
    text = '输出：[{"index":1,"suggestion":"2"}] 完毕'
    data = extract_json(text)
    assert data[0]["suggestion"] == "2"


def test_extract_json_invalid():
    with pytest.raises(ValueError):
        extract_json("完全没有 JSON")


def test_normalize_fills_defaults():
    raw = [{"index": 1, "topic": "加法", "reasoning": "直接相加", "suggestion": "2", "confidence": 0.95}]
    items = normalize(raw, QUESTIONS)
    assert len(items) == 2                     # 第 2 题模型没答，应补一条
    assert items[0]["needs_check"] is False
    assert items[1]["needs_check"] is True
    assert "人工分析" in items[1]["note"]


def test_normalize_clamps_confidence():
    raw = [{"index": 1, "confidence": 5}, {"index": 2, "confidence": -3}]
    items = normalize(raw, QUESTIONS)
    assert items[0]["confidence"] == 1.0
    assert items[1]["confidence"] == 0.0
    assert items[1]["needs_check"] is True


def test_normalize_dict_wrapper():
    raw = {"items": [{"index": 1, "suggestion": "2", "confidence": 0.7}]}
    items = normalize(raw, QUESTIONS)
    assert items[0]["index"] == 1
    assert items[0]["needs_check"] is False
