# -*- coding: utf-8 -*-
"""
SQLite 数据库模块
提供数据库连接和初始化
"""

import json
import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent.parent / "data" / "xiaolvbao.db"


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """创建表结构（如果不存在）"""
    # 确保 data 目录存在
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cases (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            tags TEXT,
            facts TEXT,
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS hypotheses (
            id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            content TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'pending',
            verification_result TEXT,
            created_at TEXT,
            FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS timeline (
            id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            content TEXT NOT NULL,
            date TEXT,
            created_at TEXT,
            FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
        );
    """)
    try:
        conn.execute("ALTER TABLE cases ADD COLUMN facts TEXT")
    except Exception:
        pass
    conn.commit()
    conn.close()
    print(f"[DB] Database initialized at {DB_PATH}")


# ============ Cases ============

def db_create_case(case: dict) -> dict:
    """创建案例"""
    conn = get_db()
    conn.execute(
        ("INSERT INTO cases (id, title, description, tags, facts, created_at, updated_at) "
         "VALUES (?, ?, ?, ?, ?, ?, ?)"),
        (
            case["id"],
            case["title"],
            case.get("description", ""),
            ",".join(case.get("tags", [])) if case.get("tags") else "",
            case.get("facts", ""),
            case["created_at"],
            case["updated_at"],
        ),
    )
    conn.commit()
    conn.close()
    return case


def db_update_case(case_id: str, updates: dict) -> dict:
    """更新案例"""
    conn = get_db()
    fields = []
    values = []
    for k in ("title", "description", "facts", "tags"):
        if k in updates:
            fields.append(f"{k} = ?")
            values.append(",".join(updates[k]) if k == "tags" else updates[k])
    if not fields:
        conn.close()
        return db_get_case(case_id)
    fields.append("updated_at = ?")
    values.append(datetime.now().isoformat())
    values.append(case_id)
    conn.execute(f"UPDATE cases SET {', '.join(fields)} WHERE id = ?", tuple(values))
    conn.commit()
    conn.close()
    return db_get_case(case_id)


def db_list_cases() -> list:
    """列出所有案例"""
    conn = get_db()
    rows = conn.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
    conn.close()
    cases = []
    for row in rows:
        cases.append({
            "id": row["id"],
            "title": row["title"],
            "description": row["description"] or "",
            "tags": row["tags"].split(",") if row["tags"] else [],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        })
    return cases


def db_get_case(case_id: str) -> dict:
    """获取单个案例"""
    conn = get_db()
    row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"] or "",
        "tags": row["tags"].split(",") if row["tags"] else [],
        "facts": row["facts"] if row["facts"] else "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


# ============ Hypotheses ============

def db_create_hypothesis(hypothesis: dict) -> dict:
    """创建假设"""
    conn = get_db()
    conn.execute(
        """INSERT INTO hypotheses (id, case_id, content, description, status, verification_result, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            hypothesis["id"],
            hypothesis["case_id"],
            hypothesis["content"],
            hypothesis["description"],
            hypothesis["status"],
            hypothesis.get("verification_result"),
            hypothesis["created_at"],
        ),
    )
    conn.commit()
    conn.close()
    return hypothesis


def db_list_hypotheses(case_id: str) -> list:
    """列出案例的所有假设"""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM hypotheses WHERE case_id = ? ORDER BY created_at DESC",
        (case_id,),
    ).fetchall()
    conn.close()
    hypotheses = []
    for row in rows:
        hypotheses.append({
            "id": row["id"],
            "case_id": row["case_id"],
            "content": row["content"],
            "description": row["description"] or "",
            "status": row["status"],
            "verification_result": json.loads(row["verification_result"]) if row["verification_result"] else None,
            "created_at": row["created_at"],
        })
    return hypotheses


def db_get_hypothesis(hyp_id: str) -> dict:
    """获取假设"""
    conn = get_db()
    row = conn.execute("SELECT * FROM hypotheses WHERE id = ?", (hyp_id,)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "content": row["content"],
        "description": row["description"] or "",
        "status": row["status"],
        "verification_result": json.loads(row["verification_result"]) if row["verification_result"] else None,
        "created_at": row["created_at"],
    }


def db_update_hypothesis(hyp_id: str, updates: dict) -> dict:
    """更新假设"""
    conn = get_db()
    set_parts = []
    values = []
    for key, value in updates.items():
        if key == "verification_result":
            value = json.dumps(value)
        set_parts.append(f"{key} = ?")
        values.append(value)
    values.append(hyp_id)
    conn.execute(f"UPDATE hypotheses SET {', '.join(set_parts)} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return db_get_hypothesis(hyp_id)


def db_delete_hypothesis(hyp_id: str) -> bool:
    """删除假设"""
    conn = get_db()
    cursor = conn.execute("DELETE FROM hypotheses WHERE id = ?", (hyp_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


# ============ Timeline ============

def db_create_timeline_entry(entry: dict) -> dict:
    """创建时间线条目"""
    conn = get_db()
    conn.execute(
        """INSERT INTO timeline (id, case_id, content, date, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (
            entry["id"],
            entry["case_id"],
            entry["content"],
            entry.get("date"),
            entry["created_at"],
        ),
    )
    conn.commit()
    conn.close()
    return entry


def db_list_timeline(case_id: str) -> list:
    """列出案例的时间线"""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM timeline WHERE case_id = ? ORDER BY date ASC, created_at ASC",
        (case_id,),
    ).fetchall()
    conn.close()
    entries = []
    for row in rows:
        entries.append({
            "id": row["id"],
            "case_id": row["case_id"],
            "content": row["content"],
            "date": row["date"] or "",
            "created_at": row["created_at"],
        })
    return entries


def db_get_timeline_entry(entry_id: str) -> dict:
    """获取时间线条目"""
    conn = get_db()
    row = conn.execute("SELECT * FROM timeline WHERE id = ?", (entry_id,)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "content": row["content"],
        "date": row["date"] or "",
        "created_at": row["created_at"],
    }


def db_delete_timeline_entry(entry_id: str) -> bool:
    """删除时间线条目"""
    conn = get_db()
    cursor = conn.execute("DELETE FROM timeline WHERE id = ?", (entry_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted
