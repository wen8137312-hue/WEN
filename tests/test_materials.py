# -*- coding: utf-8 -*-
"""资料库测试：分块、分词、检索打分、上下文拼装。"""
from __future__ import annotations

from materials import store


def test_chunk_text_splits_and_keeps_content():
    text = "操作系统进程调度。" * 200
    chunks = store.chunk_text(text, size=200, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) > 30 for c in chunks)
    assert "进程调度" in chunks[0]


def test_chunk_text_empty():
    assert store.chunk_text("   ") == []


def test_tokenize_chinese_bigram_and_english():
    tokens = store.tokenize("进程调度 CPU scheduling")
    assert "进程" in tokens
    assert "调度" in tokens
    assert "cpu" in tokens
    assert "scheduling" in tokens


def test_search_ranks_relevant_chunk_first():
    chunks = [
        {"source": "操作系统.pdf", "text": "进程是资源分配的基本单位，线程是调度的基本单位。"},
        {"source": "网络.pdf", "text": "TCP 三次握手建立连接，四次挥手断开。"},
        {"source": "数据结构.pdf", "text": "二叉搜索树的查找复杂度是 O(log n)。"},
    ]
    hits = store.search(chunks, "进程和线程的区别", top_k=2)
    assert hits and hits[0]["source"] == "操作系统.pdf"
    assert hits[0]["score"] > 0


def test_search_no_match_returns_empty():
    chunks = [{"source": "a.pdf", "text": "完全无关的内容"}]
    assert store.search(chunks, "量子力学", top_k=3) == []


def test_build_context_contains_source_marker():
    chunks = [{"source": "操作系统.pdf", "text": "进程调度算法包括先来先服务、时间片轮转。"}]
    ctx = store.build_context(chunks, "进程调度算法")
    assert "[操作系统.pdf]" in ctx
    assert "时间片轮转" in ctx


def test_build_context_empty_when_no_material():
    assert store.build_context([], "任何问题") == ""
