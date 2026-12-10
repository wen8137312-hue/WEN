"""课程资料库：导入 PDF / DOCX / PPTX / TXT / MD，抽取文本并按相关度检索。

设计：
- 抽取在导入时完成一次，结果落库（materials 表），检索时不再读文件；
- 检索用轻量关键词打分（中文 bigram + 英文单词），不引入向量库；
- 检索结果带来源文件名与片段，便于在 AI 输出里标注依据。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

SUPPORTED = {".pdf", ".docx", ".pptx", ".txt", ".md", ".markdown", ".doc"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def extract_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages[:200]:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(parts)


def extract_docx(path: Path) -> str:
    import docx

    doc = docx.Document(str(path))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def extract_pptx(path: Path) -> str:
    from pptx import Presentation

    prs = Presentation(str(path))
    parts = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                text = shape.text_frame.text.strip()
                if text:
                    parts.append(text)
    return "\n".join(parts)


def extract_text(path: Path) -> str:
    """按扩展名抽取文本；不支持的类型抛 ValueError。"""
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_pdf(path)
    if ext == ".docx":
        return extract_docx(path)
    if ext == ".pptx":
        return extract_pptx(path)
    if ext in (".txt", ".md", ".markdown"):
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"不支持的文件类型：{ext}（支持 pdf/docx/pptx/txt/md）")


def chunk_text(text: str, size: int = 700, overlap: int = 100) -> list[str]:
    text = _norm(text)
    if not text:
        return []
    # 短文档（笔记、单页讲义）整段保留，不能因为短就丢掉
    if len(text) <= size:
        return [text] if len(text) >= 8 else []
    chunks = []
    step = max(1, size - overlap)
    for i in range(0, len(text), step):
        piece = text[i:i + size].strip()
        if len(piece) >= 20:
            chunks.append(piece)
    return chunks


def tokenize(text: str) -> set[str]:
    """中文取 bigram，英文数字取单词，用于打分。"""
    text = (text or "").lower()
    tokens: set[str] = set()
    for word in re.findall(r"[a-z0-9]{2,}", text):
        tokens.add(word)
    cjk = re.findall(r"[\u4e00-\u9fff]", text)
    for i in range(len(cjk) - 1):
        tokens.add(cjk[i] + cjk[i + 1])
    return tokens


def score(query_tokens: set[str], chunk: str) -> float:
    if not query_tokens:
        return 0.0
    ct = tokenize(chunk)
    if not ct:
        return 0.0
    hit = len(query_tokens & ct)
    return hit / (len(query_tokens) ** 0.5) if hit else 0.0


def search(chunks: list[dict[str, Any]], query: str, top_k: int = 4,
           course: str = "") -> list[dict[str, Any]]:
    """chunks: [{source, text, course}]；返回按分数排序的前 top_k 条。

    指定 course 时，同课程资料加权（x1.5），但不是硬过滤——
    其他课程的资料仍可能相关，只是排在后面。
    """
    qt = tokenize(query)
    scored = []
    for c in chunks:
        s = score(qt, c.get("text", ""))
        if s <= 0:
            continue
        if course and c.get("course") == course:
            s *= 1.5
        scored.append({"source": c.get("source", ""), "course": c.get("course", ""),
                       "text": c.get("text", ""), "score": round(s, 3)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


def build_context(materials: list[dict], query: str, top_k: int = 4, max_chars: int = 2400,
                  course: str = "") -> str:
    """把检索结果拼成给模型的参考资料文本（带来源与课程标注）。"""
    hits = search(materials, query, top_k, course=course)
    if not hits:
        return ""
    lines = ["以下是课程资料中的相关片段（仅供参考，引用时请写明来源）："]
    used = 0
    for h in hits:
        tag = h["source"] + (f" · {h['course']}" if h.get("course") else "")
        block = f"[{tag}] {h['text']}"
        if used + len(block) > max_chars:
            break
        lines.append(block)
        used += len(block)
    return "\n\n".join(lines)
