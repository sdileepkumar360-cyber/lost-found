"""SQLite persistence for the Lost & Found Detective AI."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


DB_PATH = Path(os.environ.get("LOST_FOUND_DB_PATH", Path(__file__).with_name("lost_found.db")))


@contextmanager
def connect(db_path: Path | str = DB_PATH):
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: Path | str = DB_PATH) -> None:
    with connect(db_path) as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('owner','finder','admin')),
                demo_account INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_type TEXT NOT NULL CHECK(report_type IN ('lost','found')),
                user_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT NOT NULL,
                event_time TEXT NOT NULL,
                brand TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL DEFAULT '',
                visible_characteristics TEXT NOT NULL DEFAULT '',
                confidential_characteristics TEXT NOT NULL DEFAULT '{}',
                custody_location TEXT NOT NULL DEFAULT '',
                image_path TEXT,
                image_hash TEXT,
                fingerprint TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lost_report_id INTEGER NOT NULL,
                found_report_id INTEGER NOT NULL,
                score REAL NOT NULL,
                breakdown TEXT NOT NULL,
                explanation TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'potential',
                created_at TEXT NOT NULL,
                UNIQUE(lost_report_id, found_report_id),
                FOREIGN KEY(lost_report_id) REFERENCES reports(id),
                FOREIGN KEY(found_report_id) REFERENCES reports(id)
            );
            CREATE TABLE IF NOT EXISTS verification_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL,
                claimant_user_id INTEGER NOT NULL,
                answers TEXT NOT NULL,
                score REAL NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(match_id) REFERENCES matches(id),
                FOREIGN KEY(claimant_user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS recoveries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL UNIQUE,
                claimant_user_id INTEGER NOT NULL,
                code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending',
                meeting_location TEXT NOT NULL,
                approved_by INTEGER,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(match_id) REFERENCES matches(id),
                FOREIGN KEY(claimant_user_id) REFERENCES users(id),
                FOREIGN KEY(approved_by) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_name TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def utc_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def insert_user(name: str, role: str, db_path: Path | str = DB_PATH) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            "INSERT INTO users(name, role) VALUES (?, ?)", (name, role)
        )
        return int(cursor.lastrowid)


def get_users(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        return [dict(row) for row in db.execute("SELECT * FROM users ORDER BY id")]


def get_user(user_id: int, db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    with connect(db_path) as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row) if row else None


def insert_report(
    *,
    report_type: str,
    user_id: int,
    item_name: str,
    category: str,
    description: str,
    location: str,
    event_time: str,
    brand: str = "",
    color: str = "",
    visible_characteristics: str = "",
    confidential_characteristics: dict[str, str] | None = None,
    custody_location: str = "",
    image_path: str | None = None,
    image_hash: str | None = None,
    fingerprint: dict[str, Any] | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO reports(
                report_type,user_id,item_name,category,description,location,event_time,
                brand,color,visible_characteristics,confidential_characteristics,
                custody_location,image_path,image_hash,fingerprint,status,created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                report_type,
                user_id,
                item_name,
                category,
                description,
                location,
                event_time,
                brand,
                color,
                visible_characteristics,
                json.dumps(confidential_characteristics or {}),
                custody_location,
                image_path,
                image_hash,
                json.dumps(fingerprint or {}),
                utc_now(),
            ),
        )
        return int(cursor.lastrowid)


def get_reports(
    report_type: str | None = None, db_path: Path | str = DB_PATH
) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        query = "SELECT r.*, u.name AS user_name FROM reports r JOIN users u ON u.id=r.user_id"
        params: tuple[Any, ...] = ()
        if report_type:
            query += " WHERE r.report_type=?"
            params = (report_type,)
        query += " ORDER BY r.created_at DESC"
        rows = db.execute(query, params).fetchall()
        return [_deserialize_report(row) for row in rows]


def get_report(report_id: int, db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    with connect(db_path) as db:
        row = db.execute(
            """
            SELECT r.*, u.name AS user_name FROM reports r
            JOIN users u ON u.id=r.user_id WHERE r.id=?
            """,
            (report_id,),
        ).fetchone()
        return _deserialize_report(row) if row else None


def update_report_fingerprint(
        report_id: int,
        image_hash: str | None,
        fingerprint: dict[str, Any],
        db_path: Path | str = DB_PATH,
) -> None:
        with connect(db_path) as db:
            db.execute(
                "UPDATE reports SET image_hash=?, fingerprint=? WHERE id=?",
                (image_hash, json.dumps(fingerprint), report_id),
            )


def _deserialize_report(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["confidential_characteristics"] = json.loads(
        item["confidential_characteristics"]
    )
    item["fingerprint"] = json.loads(item["fingerprint"])
    return item


def insert_match(
    lost_id: int,
    found_id: int,
    score: float,
    breakdown: dict[str, float],
    explanation: str,
    db_path: Path | str = DB_PATH,
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO matches(lost_report_id,found_report_id,score,breakdown,
                                explanation,status,created_at)
            VALUES (?, ?, ?, ?, ?, 'potential', ?)
            ON CONFLICT(lost_report_id,found_report_id) DO UPDATE SET
                score=excluded.score, breakdown=excluded.breakdown,
                explanation=excluded.explanation, created_at=excluded.created_at
            """,
            (
                lost_id,
                found_id,
                score,
                json.dumps(breakdown),
                explanation,
                utc_now(),
            ),
        )
        row = db.execute(
            "SELECT id FROM matches WHERE lost_report_id=? AND found_report_id=?",
            (lost_id, found_id),
        ).fetchone()
        return int(row["id"])


def get_matches(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        rows = db.execute(
            """
            SELECT m.*, l.item_name AS lost_item, f.item_name AS found_item,
                   l.location AS lost_location, f.location AS found_location,
                   l.user_id AS owner_id, f.user_id AS finder_id
            FROM matches m
            JOIN reports l ON l.id=m.lost_report_id
            JOIN reports f ON f.id=m.found_report_id
            ORDER BY m.score DESC, m.created_at DESC
            """
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["breakdown"] = json.loads(item["breakdown"])
            result.append(item)
        return result


def update_match_status(
    match_id: int, status: str, db_path: Path | str = DB_PATH
) -> None:
    with connect(db_path) as db:
        db.execute("UPDATE matches SET status=? WHERE id=?", (status, match_id))


def insert_verification(
    match_id: int,
    claimant_id: int,
    answers: dict[str, str],
    score: float,
    result: str,
    db_path: Path | str = DB_PATH,
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO verification_attempts(
                match_id,claimant_user_id,answers,score,result,created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                match_id,
                claimant_id,
                json.dumps(answers),
                score,
                result,
                utc_now(),
            ),
        )
        return int(cursor.lastrowid)


def count_verification_attempts(
    match_id: int, claimant_id: int, db_path: Path | str = DB_PATH
) -> int:
    with connect(db_path) as db:
        row = db.execute(
            """
            SELECT COUNT(*) AS count FROM verification_attempts
            WHERE match_id=? AND claimant_user_id=?
            """,
            (match_id, claimant_id),
        ).fetchone()
        return int(row["count"])


def add_notification(
    user_id: int, title: str, message: str, db_path: Path | str = DB_PATH
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO notifications(user_id,title,message,created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, title, message, utc_now()),
        )
        return int(cursor.lastrowid)


def get_notifications(
    user_id: int | None = None, db_path: Path | str = DB_PATH
) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        query = "SELECT * FROM notifications"
        params: tuple[Any, ...] = ()
        if user_id is not None:
            query += " WHERE user_id=?"
            params = (user_id,)
        query += " ORDER BY created_at DESC"
        return [dict(row) for row in db.execute(query, params)]


def insert_recovery(
    match_id: int,
    claimant_id: int,
    code: str,
    meeting_location: str,
    db_path: Path | str = DB_PATH,
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO recoveries(match_id,claimant_user_id,code,status,
                                   meeting_location,created_at)
            VALUES (?, ?, ?, 'pending', ?, ?)
            """,
            (match_id, claimant_id, code, meeting_location, utc_now()),
        )
        return int(cursor.lastrowid)


def get_recoveries(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        return [
            dict(row)
            for row in db.execute(
                """
                SELECT r.*, u.name AS claimant_name, m.lost_report_id,
                       m.found_report_id
                FROM recoveries r
                JOIN users u ON u.id=r.claimant_user_id
                JOIN matches m ON m.id=r.match_id
                ORDER BY r.created_at DESC
                """
            )
        ]


def approve_recovery(
    recovery_id: int, admin_id: int, db_path: Path | str = DB_PATH
) -> None:
    with connect(db_path) as db:
        db.execute(
            "UPDATE recoveries SET status='approved', approved_by=? WHERE id=?",
            (admin_id, recovery_id),
        )


def complete_recovery(
    recovery_id: int, code: str, db_path: Path | str = DB_PATH
) -> bool:
    with connect(db_path) as db:
        row = db.execute(
            """
            SELECT id FROM recoveries
            WHERE id=? AND code=? AND status='approved'
            """,
            (recovery_id, code),
        ).fetchone()
        if not row:
            return False
        db.execute(
            """
            UPDATE recoveries SET status='completed', completed_at=?
            WHERE id=? AND status='approved'
            """,
            (utc_now(), recovery_id),
        )
        db.execute(
            """
            UPDATE reports SET status='recovered'
            WHERE id=(SELECT lost_report_id FROM matches WHERE id=
                      (SELECT match_id FROM recoveries WHERE id=?))
            """,
            (recovery_id,),
        )
        return True


def add_agent_log(
    agent_name: str,
    action: str,
    details: str,
    db_path: Path | str = DB_PATH,
) -> int:
    with connect(db_path) as db:
        cursor = db.execute(
            """
            INSERT INTO agent_logs(agent_name,action,details,created_at)
            VALUES (?, ?, ?, ?)
            """,
            (agent_name, action, details, utc_now()),
        )
        return int(cursor.lastrowid)


def get_agent_logs(limit: int = 100, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM agent_logs ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        ]


def dashboard_stats(db_path: Path | str = DB_PATH) -> dict[str, int]:
    with connect(db_path) as db:
        def count(sql: str, params: Iterable[Any] = ()) -> int:
            return int(db.execute(sql, params).fetchone()[0])

        return {
            "lost": count("SELECT COUNT(*) FROM reports WHERE report_type='lost'"),
            "found": count("SELECT COUNT(*) FROM reports WHERE report_type='found'"),
            "matches": count("SELECT COUNT(*) FROM matches"),
            "pending_verifications": count(
                "SELECT COUNT(*) FROM matches WHERE status='verification_pending'"
            ),
            "recovered": count("SELECT COUNT(*) FROM recoveries WHERE status='completed'"),
        }


def seed_api_demo(db_path: Path | str = DB_PATH) -> None:
    """Seed a minimal deployment demo without importing UI/ML dependencies."""
    init_db(db_path)
    if get_users(db_path):
        return
    owner = insert_user("Aarav (Owner)", "owner", db_path)
    finder = insert_user("Meera (Finder)", "finder", db_path)
    insert_user("Campus Admin", "admin", db_path)
    insert_report(
        report_type="lost",
        user_id=owner,
        item_name="Black leather wallet",
        category="Wallet",
        description="Slim black leather wallet with brown stitching.",
        location="College Library",
        event_time="2026-12-10T17:30",
        brand="Urban",
        color="Black",
        visible_characteristics="brown stitching, silver zipper",
        confidential_characteristics={
            "inner_lining_color": "dark green",
            "inside_sticker": "tiny mountain sticker",
            "engraved_initials": "A.K.",
        },
        db_path=db_path,
    )
    insert_report(
        report_type="found",
        user_id=finder,
        item_name="Black leather wallet",
        category="Wallet",
        description="Black leather wallet found near the library reading area.",
        location="Library",
        event_time="2026-12-10T18:10",
        brand="Urban",
        color="Black",
        visible_characteristics="brown stitching, silver zipper",
        custody_location="Campus Security Desk",
        db_path=db_path,
    )

