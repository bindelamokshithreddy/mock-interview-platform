"""SQLite database initialization and data access helpers."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "mock_interview.db")


def get_db_path() -> str:
    """Return the active SQLite database file path."""
    return os.environ.get("MOCK_INTERVIEW_DB_PATH", DEFAULT_DB_PATH)


@contextmanager
def get_connection(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection, commit on success, and always close on exit."""
    path = db_path or get_db_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def init_db(db_path: str | None = None) -> None:
    """Create application tables automatically if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'Live',
                status TEXT NOT NULL DEFAULT 'in_progress',
                total_questions INTEGER NOT NULL DEFAULT 3,
                verbal_score REAL DEFAULT 0,
                nonverbal_score REAL DEFAULT 0,
                overall_score REAL DEFAULT 0,
                summary_json TEXT DEFAULT '{}',
                started_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS interview_answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interview_id INTEGER NOT NULL,
                question_index INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                expected_keywords_json TEXT NOT NULL DEFAULT '[]',
                transcript TEXT NOT NULL DEFAULT '',
                duration_seconds REAL NOT NULL DEFAULT 0,
                word_count INTEGER NOT NULL DEFAULT 0,
                wpm REAL NOT NULL DEFAULT 0,
                filler_count INTEGER NOT NULL DEFAULT 0,
                filler_details_json TEXT NOT NULL DEFAULT '{}',
                grammar_score REAL NOT NULL DEFAULT 0,
                relevance_score REAL NOT NULL DEFAULT 0,
                verbal_score REAL NOT NULL DEFAULT 0,
                nonverbal_metrics_json TEXT NOT NULL DEFAULT '{}',
                feedback_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                UNIQUE (interview_id, question_index),
                FOREIGN KEY (interview_id) REFERENCES interviews (id) ON DELETE CASCADE
            );
            """
        )


def create_user(full_name: str, email: str, password_hash: str) -> int:
    """Insert a new user and return the new user ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (full_name.strip(), email.strip().lower(), password_hash, utc_now_iso()),
        )
        return int(cursor.lastrowid)


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Fetch a user record by email address."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Fetch a user record by primary key."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, full_name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def create_interview(
    user_id: int,
    category: str,
    total_questions: int,
    mode: str = "Live",
) -> int:
    """Create a new interview session and return its ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO interviews (user_id, category, mode, status, total_questions, started_at)
            VALUES (?, ?, ?, 'in_progress', ?, ?)
            """,
            (user_id, category, mode, total_questions, utc_now_iso()),
        )
        return int(cursor.lastrowid)


def get_interview(interview_id: int, user_id: int | None = None) -> dict[str, Any] | None:
    """Fetch a single interview record, optionally scoped to user_id."""
    query = "SELECT * FROM interviews WHERE id = ?"
    params: list[Any] = [interview_id]
    if user_id is not None:
        query += " AND user_id = ?"
        params.append(user_id)

    with get_connection() as conn:
        row = conn.execute(query, params).fetchone()
    if not row:
        return None
    record = dict(row)
    record["summary"] = json.loads(record.get("summary_json") or "{}")
    return record


def save_answer(
    interview_id: int,
    question_index: int,
    question_text: str,
    expected_keywords: list[str],
    transcript: str,
    duration_seconds: float,
    verbal_result: dict[str, Any],
    nonverbal_metrics: dict[str, Any],
) -> None:
    """Insert or update a single question's analyzed answer."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO interview_answers (
                interview_id, question_index, question_text, expected_keywords_json,
                transcript, duration_seconds, word_count, wpm, filler_count,
                filler_details_json, grammar_score, relevance_score, verbal_score,
                nonverbal_metrics_json, feedback_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(interview_id, question_index) DO UPDATE SET
                question_text = excluded.question_text,
                expected_keywords_json = excluded.expected_keywords_json,
                transcript = excluded.transcript,
                duration_seconds = excluded.duration_seconds,
                word_count = excluded.word_count,
                wpm = excluded.wpm,
                filler_count = excluded.filler_count,
                filler_details_json = excluded.filler_details_json,
                grammar_score = excluded.grammar_score,
                relevance_score = excluded.relevance_score,
                verbal_score = excluded.verbal_score,
                nonverbal_metrics_json = excluded.nonverbal_metrics_json,
                feedback_json = excluded.feedback_json,
                created_at = excluded.created_at
            """,
            (
                interview_id,
                question_index,
                question_text,
                json.dumps(expected_keywords),
                transcript,
                round(float(duration_seconds), 2),
                int(verbal_result.get("word_count", 0)),
                round(float(verbal_result.get("wpm", 0)), 1),
                int(verbal_result.get("filler_count", 0)),
                json.dumps(verbal_result.get("filler_details", {})),
                round(float(verbal_result.get("grammar_score", 0)), 1),
                round(float(verbal_result.get("relevance_score", 0)), 1),
                round(float(verbal_result.get("verbal_score", 0)), 1),
                json.dumps(nonverbal_metrics),
                json.dumps(verbal_result.get("feedback", {})),
                utc_now_iso(),
            ),
        )


def get_interview_answers(interview_id: int) -> list[dict[str, Any]]:
    """Return ordered answers for an interview with parsed JSON fields."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM interview_answers
            WHERE interview_id = ?
            ORDER BY question_index ASC
            """,
            (interview_id,),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["expected_keywords"] = json.loads(item.get("expected_keywords_json") or "[]")
        item["filler_details"] = json.loads(item.get("filler_details_json") or "{}")
        item["nonverbal_metrics"] = json.loads(item.get("nonverbal_metrics_json") or "{}")
        item["feedback"] = json.loads(item.get("feedback_json") or "{}")
        results.append(item)
    return results


def complete_interview(
    interview_id: int,
    mode: str,
    verbal_score: float,
    nonverbal_score: float,
    overall_score: float,
    summary: dict[str, Any],
) -> None:
    """Mark an interview completed with aggregate scores and report summary."""
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE interviews
            SET mode = ?,
                status = 'completed',
                verbal_score = ?,
                nonverbal_score = ?,
                overall_score = ?,
                summary_json = ?,
                completed_at = ?
            WHERE id = ?
            """,
            (
                mode,
                round(verbal_score, 1),
                round(nonverbal_score, 1),
                round(overall_score, 1),
                json.dumps(summary),
                utc_now_iso(),
                interview_id,
            ),
        )


def get_user_interviews(user_id: int) -> list[dict[str, Any]]:
    """Return all completed and in-progress interviews for a user, newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM interviews
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()

    interviews: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["summary"] = json.loads(item.get("summary_json") or "{}")
        interviews.append(item)
    return interviews


def get_user_dashboard_stats(user_id: int) -> dict[str, Any]:
    """Compute aggregate dashboard statistics and chart series for a user."""
    all_interviews = get_user_interviews(user_id)
    completed = [item for item in all_interviews if item["status"] == "completed"]
    chronological = list(reversed(completed))

    total_completed = len(completed)
    avg_overall = (
        round(sum(item["overall_score"] for item in completed) / total_completed, 1)
        if total_completed
        else 0.0
    )
    avg_verbal = (
        round(sum(item["verbal_score"] for item in completed) / total_completed, 1)
        if total_completed
        else 0.0
    )
    avg_nonverbal = (
        round(sum(item["nonverbal_score"] for item in completed) / total_completed, 1)
        if total_completed
        else 0.0
    )
    best_score = (
        round(max(item["overall_score"] for item in completed), 1)
        if total_completed
        else 0.0
    )
    latest_interview = max(
        completed,
        key=lambda item: item.get("completed_at") or item["started_at"],
        default=None,
    )

    chart_labels = [
        f"#{idx + 1} ({item['category'].replace(' Interview', '')})"
        for idx, item in enumerate(chronological)
    ]
    chart_overall = [item["overall_score"] for item in chronological]
    chart_verbal = [item["verbal_score"] for item in chronological]
    chart_nonverbal = [item["nonverbal_score"] for item in chronological]

    return {
        "total_completed": total_completed,
        "average_overall": avg_overall,
        "average_verbal": avg_verbal,
        "average_nonverbal": avg_nonverbal,
        "best_score": best_score,
        "latest_overall": latest_interview["overall_score"] if latest_interview else None,
        "recent_interviews": completed,
        "chart": {
            "labels": chart_labels,
            "overall": chart_overall,
            "verbal": chart_verbal,
            "nonverbal": chart_nonverbal,
        },
    }
