"""SQLite 存储层：课程、作业、题目、AI 分析、运行日志。"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

from config.settings import DB_FILE

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    href TEXT,
    teacher TEXT,
    updated_at INTEGER,
    UNIQUE(title, href)
);
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT NOT NULL,
    status TEXT,
    due TEXT,
    href TEXT,
    updated_at INTEGER,
    UNIQUE(title, href)
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assignment_id INTEGER,
    idx INTEGER,
    qtype TEXT,
    stem TEXT,
    options TEXT,
    updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER,
    model TEXT,
    analysis TEXT,
    answer TEXT,
    confidence REAL,
    reasoning TEXT,
    created_at INTEGER
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT,
    message TEXT,
    created_at INTEGER
);
"""


def connect(db_path: Path | str = DB_FILE) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def now() -> int:
    return int(time.time())


def log(conn: sqlite3.Connection, message: str, level: str = "info") -> None:
    conn.execute("INSERT INTO logs(level,message,created_at) VALUES(?,?,?)", (level, message, now()))
    conn.commit()


def list_logs(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    rows = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def upsert_course(conn: sqlite3.Connection, title: str, href: str = "", teacher: str = "") -> int:
    conn.execute(
        "INSERT INTO courses(title,href,teacher,updated_at) VALUES(?,?,?,?) "
        "ON CONFLICT(title,href) DO UPDATE SET teacher=excluded.teacher, updated_at=excluded.updated_at",
        (title, href, teacher, now()),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM courses WHERE title=? AND href=?", (title, href)).fetchone()
    return int(row["id"])


def list_courses(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()]


def upsert_assignment(conn: sqlite3.Connection, course_id: int | None, title: str, status: str = "",
                      due: str = "", href: str = "") -> int:
    conn.execute(
        "INSERT INTO assignments(course_id,title,status,due,href,updated_at) VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(title,href) DO UPDATE SET status=excluded.status, due=excluded.due, updated_at=excluded.updated_at",
        (course_id, title, status, due, href, now()),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM assignments WHERE title=? AND href=?", (title, href)).fetchone()
    return int(row["id"])


def list_assignments(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT a.*, c.title AS course_title FROM assignments a "
        "LEFT JOIN courses c ON c.id=a.course_id ORDER BY a.id DESC").fetchall()]


def save_questions(conn: sqlite3.Connection, assignment_id: int | None, questions: Iterable[dict]) -> int:
    count = 0
    for q in questions:
        conn.execute(
            "INSERT INTO questions(assignment_id,idx,qtype,stem,options,updated_at) VALUES(?,?,?,?,?,?)",
            (assignment_id, q.get("index"), q.get("type", ""), q.get("stem", ""),
             json.dumps(q.get("options", []), ensure_ascii=False), now()),
        )
        count += 1
    conn.commit()
    return count


def list_questions(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    rows = conn.execute("SELECT * FROM questions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["options"] = json.loads(d.get("options") or "[]")
        except Exception:
            d["options"] = []
        out.append(d)
    return out


def save_analysis(conn: sqlite3.Connection, question_id: int | None, model: str, analysis: str,
                  answer: str = "", confidence: float = 0.0, reasoning: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO analyses(question_id,model,analysis,answer,confidence,reasoning,created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (question_id, model, analysis, answer, float(confidence), reasoning, now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_analyses(conn: sqlite3.Connection, limit: int = 100) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
