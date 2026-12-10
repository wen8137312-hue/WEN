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


# ==================== 任务（一键处理作业） ====================

JOBS_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    stage TEXT,
    total INTEGER DEFAULT 0,
    done INTEGER DEFAULT 0,
    failed INTEGER DEFAULT 0,
    context TEXT,
    error TEXT,
    created_at INTEGER,
    updated_at INTEGER,
    mode TEXT DEFAULT 'assist'
);
CREATE TABLE IF NOT EXISTS job_items (
    job_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    qtype TEXT,
    stem TEXT,
    options TEXT,
    answer TEXT,
    reasoning TEXT,
    confidence REAL DEFAULT 0,
    needs_check INTEGER DEFAULT 0,
    verify_note TEXT,
    status TEXT DEFAULT 'pending',
    updated_at INTEGER,
    PRIMARY KEY (job_id, idx)
);
"""


def ensure_job_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(JOBS_SCHEMA)
    # 兼容旧数据库：补 mode 列（已存在则忽略）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()]
    if "mode" not in cols:
        try:
            conn.execute("ALTER TABLE jobs ADD COLUMN mode TEXT DEFAULT 'assist'")
        except Exception:
            pass
    conn.commit()


def create_job(conn: sqlite3.Connection, job_id: str, total: int, context: str = "") -> None:
    ensure_job_tables(conn)
    conn.execute(
        "INSERT INTO jobs(id,status,stage,total,done,failed,context,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (job_id, "pending", "init", total, 0, 0, context, now(), now()),
    )
    conn.commit()


def update_job(conn: sqlite3.Connection, job_id: str, **fields) -> None:
    if not fields:
        return
    fields["updated_at"] = now()
    cols = ", ".join("%s=?" % k for k in fields)
    vals = list(fields.values()) + [job_id]
    conn.execute("UPDATE jobs SET %s WHERE id=?" % cols, vals)
    conn.commit()


def get_job(conn: sqlite3.Connection, job_id: str) -> dict | None:
    ensure_job_tables(conn)
    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_jobs(conn: sqlite3.Connection, limit: int = 30) -> list[dict]:
    ensure_job_tables(conn)
    rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def upsert_job_item(conn: sqlite3.Connection, job_id: str, item: dict) -> None:
    ensure_job_tables(conn)
    # 兼容两种写法：引擎内部用 index/suggestion，数据库行用 idx/answer
    index = int(item.get("index", item.get("idx", 0)) or 0)
    qtype = item.get("type", item.get("qtype", ""))
    stem = item.get("stem", "")
    answer = item.get("suggestion", item.get("answer", ""))
    conn.execute(
        "INSERT INTO job_items(job_id,idx,qtype,stem,options,answer,reasoning,confidence,"
        "needs_check,verify_note,status,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(job_id,idx) DO UPDATE SET qtype=excluded.qtype, stem=excluded.stem, "
        "options=excluded.options, answer=excluded.answer, reasoning=excluded.reasoning, "
        "confidence=excluded.confidence, needs_check=excluded.needs_check, "
        "verify_note=excluded.verify_note, status=excluded.status, updated_at=excluded.updated_at",
        (
            job_id, index, qtype, stem,
            json.dumps(item.get("options", []), ensure_ascii=False),
            answer, item.get("reasoning", ""),
            float(item.get("confidence", 0) or 0),
            1 if item.get("needs_check") else 0,
            item.get("verify_note", ""), item.get("status", "pending"), now(),
        ),
    )
    conn.commit()


def get_job_items(conn: sqlite3.Connection, job_id: str) -> list[dict]:
    ensure_job_tables(conn)
    rows = conn.execute("SELECT * FROM job_items WHERE job_id=? ORDER BY idx", (job_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["options"] = json.loads(d.get("options") or "[]")
        except Exception:
            d["options"] = []
        out.append(d)
    return out


# ==================== 课程资料 / 错题本 ====================

MATERIALS_SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    course TEXT DEFAULT '',
    path TEXT,
    chars INTEGER DEFAULT 0,
    chunks TEXT,
    created_at INTEGER,
    UNIQUE(name, path)
);
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT,
    idx INTEGER,
    qtype TEXT,
    stem TEXT,
    my_answer TEXT,
    ai_answer TEXT,
    knowledge TEXT,
    note TEXT,
    created_at INTEGER
);
"""


def ensure_extra_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(MATERIALS_SCHEMA)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(materials)").fetchall()]
    if "course" not in cols:
        try:
            conn.execute("ALTER TABLE materials ADD COLUMN course TEXT DEFAULT ''")
        except Exception:
            pass
    conn.commit()


def add_material(conn: sqlite3.Connection, name: str, path: str, chunks: list[str],
                 course: str = "") -> int:
    ensure_extra_tables(conn)
    conn.execute(
        "INSERT INTO materials(name,path,course,chars,chunks,created_at) VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(name,path) DO UPDATE SET course=excluded.course, chars=excluded.chars, "
        "chunks=excluded.chunks, created_at=excluded.created_at",
        (name, path, course, sum(len(c) for c in chunks), json.dumps(chunks, ensure_ascii=False), now()),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM materials WHERE name=? AND path=?", (name, path)).fetchone()
    return int(row["id"])


def list_materials(conn: sqlite3.Connection) -> list[dict]:
    ensure_extra_tables(conn)
    rows = conn.execute(
        "SELECT id,name,path,course,chars,created_at FROM materials ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def all_material_chunks(conn: sqlite3.Connection) -> list[dict]:
    """返回 [{source, text}]，供检索使用。"""
    ensure_extra_tables(conn)
    out: list[dict] = []
    for row in conn.execute("SELECT name, course, chunks FROM materials").fetchall():
        try:
            chunks = json.loads(row["chunks"] or "[]")
        except Exception:
            chunks = []
        for c in chunks:
            out.append({"source": row["name"], "course": row["course"] or "", "text": c})
    return out


def delete_material(conn: sqlite3.Connection, material_id: int) -> bool:
    ensure_extra_tables(conn)
    cur = conn.execute("DELETE FROM materials WHERE id=?", (material_id,))
    conn.commit()
    return cur.rowcount > 0


def add_mistake(conn: sqlite3.Connection, job_id: str, idx: int, qtype: str, stem: str,
                my_answer: str = "", ai_answer: str = "", knowledge: str = "", note: str = "") -> int:
    ensure_extra_tables(conn)
    cur = conn.execute(
        "INSERT INTO mistakes(job_id,idx,qtype,stem,my_answer,ai_answer,knowledge,note,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (job_id, idx, qtype, stem, my_answer, ai_answer, knowledge, note, now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_mistakes(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    ensure_extra_tables(conn)
    rows = conn.execute("SELECT * FROM mistakes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def delete_mistake(conn: sqlite3.Connection, mistake_id: int) -> bool:
    ensure_extra_tables(conn)
    cur = conn.execute("DELETE FROM mistakes WHERE id=?", (mistake_id,))
    conn.commit()
    return cur.rowcount > 0


def mistake_stats(conn: sqlite3.Connection) -> dict:
    ensure_extra_tables(conn)
    rows = conn.execute(
        "SELECT qtype, COUNT(*) AS n FROM mistakes GROUP BY qtype ORDER BY n DESC").fetchall()
    total = conn.execute("SELECT COUNT(*) AS n FROM mistakes").fetchone()["n"]
    return {"total": total, "by_type": [dict(r) for r in rows]}
