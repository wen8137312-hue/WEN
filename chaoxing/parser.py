"""学习通页面解析：纯函数，输入 HTML 字符串，输出结构化数据。

全部基于标准库 html.parser，便于单元测试，不依赖浏览器。
网页结构可能变化，这里集中放置所有选择器/正则，便于维护。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

# ---------------- DOM 解析基础 ----------------

VOID_TAGS = {"br", "img", "input", "hr", "meta", "link", "source"}


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["Node"] = field(default_factory=list)
    text: str = ""
    parent: "Node | None" = None

    def classes(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def find_all(self, tag: str | None = None, cls: str | None = None) -> list["Node"]:
        out: list[Node] = []
        for ch in self.children:
            if (tag is None or ch.tag == tag) and (cls is None or cls in ch.classes()):
                out.append(ch)
            out.extend(ch.find_all(tag, cls))
        return out

    def all_text(self) -> str:
        parts = [self.text]
        for ch in self.children:
            parts.append(ch.all_text())
        return "".join(parts)

    def clean_text(self) -> str:
        return re.sub(r"\s+", " ", self.all_text()).strip()


class _DomBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data.strip():
            self.stack[-1].text += data


def parse_html(html: str) -> Node:
    b = _DomBuilder()
    b.feed(html or "")
    return b.root


# ---------------- 页面类型识别 ----------------

LOGIN_MARKERS = ("passport2.chaoxing.com", "login", "登录", "请输入手机号", "请登录")


def detect_page(html: str, url: str = "") -> str:
    low = (html or "").lower()
    if "passport2.chaoxing.com" in (url or "").lower() or "请输入手机号" in html:
        return "login"
    # 作业列表
    if ("作业" in html and ("未交" in html or "待做" in html or "已完成" in html)) or "work-list" in low:
        return "assignment_list"
    # 题目页
    if ("单选题" in html or "多选题" in html or "判断题" in html or "填空题" in html) and \
       ("A." in html or "选项" in html or "answerbg" in low):
        return "assignment_detail"
    if "课程" in html and ("我的课程" in html or "course" in low):
        return "course_list"
    return "unknown"


def is_chaoxing(url: str) -> bool:
    return "chaoxing.com" in (url or "").lower()


def is_login_url(url: str, html: str = "") -> bool:
    u = (url or "").lower()
    return "passport2.chaoxing.com" in u or "/login" in u or detect_page(html, url) == "login"


# ---------------- 课程列表 ----------------

COURSE_TITLE_ATTR = ("course", "title")
COURSE_LINK_RE = re.compile(r"/visit/(?:course|interaction)", re.I)


def parse_courses(html: str) -> list[dict[str, Any]]:
    root = parse_html(html)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in root.find_all("a"):
        href = a.attrs.get("href", "")
        title = a.clean_text() or a.attrs.get("title", "")
        if not title or len(title) < 2:
            continue
        looks_like_course = bool(COURSE_LINK_RE.search(href)) or any(
            k in (a.attrs.get("class") or "") for k in ("course", "courseName", "color1")
        )
        if not looks_like_course:
            continue
        key = f"{title}|{href}"
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "href": href, "teacher": ""})
    return out


# ---------------- 作业列表 ----------------

DUE_RE = re.compile(r"(截止[:：]?\s*)?(20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2})?)")
STATUS_WORDS = ("未交", "待做", "未开始", "已完成", "已交", "待批阅", "已批阅", "进行中", "已过期")


def parse_assignments(html: str) -> list[dict[str, Any]]:
    root = parse_html(html)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    # 1) 结构化行：<li>/<tr> 内同时含标题与状态
    for container in root.find_all("li") + root.find_all("tr") + root.find_all("div"):
        text = container.clean_text()
        if not text or len(text) > 300:
            continue
        status = next((w for w in STATUS_WORDS if w in text), "")
        if not status:
            continue
        link = None
        anchors = container.find_all("a")
        if anchors:
            link = anchors[0]
        title = (link.clean_text() if link else "") or text[:60]
        href = link.attrs.get("href", "") if link else ""
        due_m = DUE_RE.search(text)
        due = due_m.group(2) if due_m else ""
        key = f"{title}|{href}"
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title.strip(), "status": status, "due": due, "href": href})
    return out


# ---------------- 题目解析 ----------------

QTYPE_WORDS = ("单选题", "多选题", "判断题", "填空题", "简答题", "论述题", "名词解释", "计算题")
# 只用于给题目打类型标签，不参与切分（“其他”几乎每页都有，会造成误判）
QTYPE_LABEL_ONLY = ("其他",)

# 明显不是题干的特征：JS / CSS 片段、登录页文案
CODE_MARKERS = ("$(function", "function (", "document.", "var ", "let ", "=>", "{", "}",
                ".css", "querySelector", "addEventListener", "<script")
LOGIN_MARKERS_TEXT = ("登录", "隐私政策", "用户协议", "CARSI", "扫码", "验证码")


def _looks_like_junk(text: str) -> bool:
    low = text.lower()
    if any(m in text for m in CODE_MARKERS) or any(m in low for m in ("{", "}", "();", "$(")):
        return True
    if sum(1 for m in LOGIN_MARKERS_TEXT if m in text) >= 3 and len(text) < 400:
        return True
    # 全是符号或极短
    letters = sum(1 for ch in text if ch.isalnum())
    if letters < 6:
        return True
    return False
OPTION_RE = re.compile(r"^\s*([A-H])\s*[\.、．:：)）]\s*(.+)$", re.S)


def parse_questions(html: str, strict: bool = False) -> list[dict[str, Any]]:
    """从作业详情页提取题目。

    strict=True 时（页面类型已判定为作业详情才用）：
      - 必须命中题型关键词，且题干不能像 JS/CSS 片段；
      - 过滤掉误判块，返回去重后的结果。
    strict=False 时保持宽松，用于调试。
    """
    root = parse_html(html)
    blocks: list[Node] = []
    for node in root.find_all("div"):
        cls = " ".join(node.classes()).lower()
        if any(k in cls for k in ("question", "timu", "stem", "q-body", "answerbg")):
            blocks.append(node)

    questions: list[dict[str, Any]] = []
    if blocks:
        ids = {id(b) for b in blocks}
        inner = [b for b in blocks if not any(id(c) in ids for c in b.children)]
        for i, b in enumerate(inner, 1):
            q = _question_from_node(b, i)
            if q and not (strict and _looks_like_junk(q["stem"])):
                questions.append(q)
        if questions:
            return _dedupe(questions)

    # 退化：按题型关键词切分纯文本（strict 下要求至少 2 处命中，降低误判）
    text = root.all_text()
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    hits = list(re.finditer("|".join(QTYPE_WORDS), text))
    if not hits:
        return []
    if strict and len(hits) < 2:
        return []
    idxs = [m.start() for m in hits]
    idxs.append(len(text))
    for n in range(len(idxs) - 1):
        chunk = text[idxs[n]:idxs[n + 1]].strip()
        q = _question_from_text(chunk, n + 1)
        if not q:
            continue
        if strict and _looks_like_junk(q["stem"]):
            continue
        questions.append(q)
    return _dedupe(questions)


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for q in items:
        key = re.sub(r"\s+", "", q.get("stem", ""))[:80]
        if not key or key in seen:
            continue
        seen.add(key)
        q["index"] = len(out) + 1
        out.append(q)
    return out


def _question_from_node(node: Node, index: int) -> dict[str, Any] | None:
    text = node.clean_text()
    if not text or len(text) < 4:
        return None
    return _question_from_text(text, index)


INLINE_OPTION_RE = re.compile(r"([A-H])\s*[\.、．:：)）]\s*(.*?)(?=(?:[A-H]\s*[\.、．:：)）])|$)", re.S)


def _question_from_text(text: str, index: int) -> dict[str, Any] | None:
    text = text.strip()
    if not text:
        return None
    qtype = next((w for w in QTYPE_WORDS if w in text[:20]), "")
    # 先按行拆（题库常见一行一个选项）
    options: list[dict[str, str]] = []
    lines = [ln.strip() for ln in re.split(r"[\r\n]+", text) if ln.strip()]
    stem_lines: list[str] = []
    for ln in lines:
        m = OPTION_RE.match(ln)
        if m:
            options.append({"key": m.group(1), "text": m.group(2).strip()})
        else:
            if not options:
                stem_lines.append(ln)
    stem = " ".join(stem_lines).strip()

    # 行内没有拆出来时，按“A. … B. …”内联格式再拆一次
    if not options:
        m0 = INLINE_OPTION_RE.search(text)
        if m0 and m0.start() > 0:
            stem = text[:m0.start()].strip()
            for m in INLINE_OPTION_RE.finditer(text[m0.start():]):
                key, val = m.group(1), m.group(2).strip(" ；;")
                if val:
                    options.append({"key": key, "text": val[:300]})
    if qtype and stem.startswith(qtype):
        stem = stem[len(qtype):].strip(" ：:、.")
    if not stem and options:
        stem = text[:60]
    return {
        "index": index,
        "type": qtype or "未知",
        "stem": stem[:2000],
        "options": options,
    }


def to_json_payload(questions: list[dict], assignment: dict | None = None) -> dict[str, Any]:
    return {
        "assignment": assignment or {},
        "questions": questions,
        "count": len(questions),
    }


COUNT_PATTERNS = (
    r"共\s*(\d{1,3})\s*题",
    r"题目数[量]?[:：]?\s*(\d{1,3})",
    r"本卷共\s*(\d{1,3})\s*题",
    r"/\s*(\d{1,3})\s*题",
    r"(\d{1,3})\s*道题",
)


CHAPTER_HREF_RE = re.compile(r"(/mycourse/|/chapter/|/knowledge/|chapterId=)", re.I)
CHAPTER_TITLE_RE = re.compile(r"^(第[一二三四五六七八九十百0-9]+[章节]|Chapter\s*\d+|\d+(\.\d+)+)", re.I)


def parse_chapters(html: str) -> list[dict[str, Any]]:
    """解析课程目录里的章节（尽力而为：学习通目录结构各校不同）。

    识别依据：链接指向 /mycourse/ 或 /chapter/，或文本形如“第一章 …”。
    """
    root = parse_html(html)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in root.find_all("a"):
        href = a.attrs.get("href", "")
        title = a.clean_text() or a.attrs.get("title", "")
        if not title or len(title) < 2 or len(title) > 120:
            continue
        hit = bool(CHAPTER_HREF_RE.search(href)) or bool(CHAPTER_TITLE_RE.match(title))
        if not hit:
            continue
        key = f"{title}|{href}"
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "href": href})
    return out


def count_hint(html: str) -> int | None:
    """从页面文字里猜“总题数”，用于和提取结果对比（学习通常显示“共 20 题”）。"""
    text = re.sub(r"<[^>]+>", " ", html or "")
    text = re.sub(r"\s+", " ", text)
    for pat in COUNT_PATTERNS:
        m = re.search(pat, text)
        if m:
            try:
                n = int(m.group(1))
                if 0 < n <= 300:
                    return n
            except Exception:
                continue
    return None
