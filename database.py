"""Database initialization and data access helpers."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Generator

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    class _PsycopgUnavailable:
        @staticmethod
        def connect(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError(
                "PostgreSQL support is unavailable. Install a working psycopg "
                "binary or run the app with DATABASE_URL unset."
            )

    psycopg = _PsycopgUnavailable()
    dict_row = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "mock_interview.db")


def get_db_path() -> str:
    """Return the active SQLite database file path."""
    return os.environ.get("MOCK_INTERVIEW_DB_PATH", DEFAULT_DB_PATH)


def _get_database_url(db_path: str | None = None) -> str | None:
    if db_path is not None:
        return None
    return os.environ.get("DATABASE_URL") or None


class DuplicateEmailError(Exception):
    """Raised when an account already uses the requested email address."""


class _PostgresConnection:
    def __init__(self, connection: Any) -> None:
        self._connection = connection

    def execute(self, query: str, parameters: tuple[Any, ...] = ()) -> Any:
        return self._connection.execute(query.replace("?", "%s"), parameters)

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)


@contextmanager
def get_connection(db_path: str | None = None) -> Generator[Any, None, None]:
    """Open the configured PostgreSQL or SQLite connection."""
    database_url = _get_database_url(db_path)
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = "postgresql://" + database_url[len("postgres://") :]
        raw_connection = psycopg.connect(database_url, row_factory=dict_row)
        try:
            yield _PostgresConnection(raw_connection)
            raw_connection.commit()
        except Exception:
            raw_connection.rollback()
            raise
        finally:
            raw_connection.close()
        return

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
    is_postgres = _get_database_url(db_path) is not None
    primary_key = "BIGSERIAL PRIMARY KEY" if is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
    id_type = "BIGINT" if is_postgres else "INTEGER"
    with get_connection(db_path) as conn:
        schema = """
            CREATE TABLE IF NOT EXISTS users (
                id __PRIMARY_KEY__,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interviews (
                id __PRIMARY_KEY__,
                user_id __ID_TYPE__ NOT NULL,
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
                id __PRIMARY_KEY__,
                interview_id __ID_TYPE__ NOT NULL,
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
        schema = schema.replace("__PRIMARY_KEY__", primary_key).replace("__ID_TYPE__", id_type)
        conn.executescript(schema)


def create_user(full_name: str, email: str, password_hash: str) -> int:
    """Insert a new user and return the new user ID."""
    with get_connection() as conn:
        query = """
            INSERT INTO users (full_name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
        """
        parameters = (full_name.strip(), email.strip().lower(), password_hash, utc_now_iso())
        try:
            if isinstance(conn, _PostgresConnection):
                row = conn.execute(query + " RETURNING id", parameters).fetchone()
                return int(row["id"])
            cursor = conn.execute(query, parameters)
            return int(cursor.lastrowid)
        except Exception as error:
            if _is_duplicate_email_error(error):
                raise DuplicateEmailError from error
            raise


def _is_duplicate_email_error(error: Exception) -> bool:
    if isinstance(error, sqlite3.IntegrityError):
        return "UNIQUE constraint failed: users.email" in str(error)
    diagnostic = getattr(error, "diag", None)
    return (
        getattr(error, "sqlstate", None) == "23505"
        and getattr(diagnostic, "constraint_name", None) == "users_email_key"
    )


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
        query = """
            INSERT INTO interviews (user_id, category, mode, status, total_questions, started_at)
            VALUES (?, ?, ?, 'in_progress', ?, ?)
        """
        parameters = (user_id, category, mode, total_questions, utc_now_iso())
        if isinstance(conn, _PostgresConnection):
            row = conn.execute(query + " RETURNING id", parameters).fetchone()
            return int(row["id"])
        cursor = conn.execute(query, parameters)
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


def _build_practice_recommendation(completed: list[dict[str, Any]]) -> dict[str, Any]:
    if not completed:
        return {
            "category": "HR Interview",
            "focus": "Build your baseline",
            "reason": "Complete an interview and your dashboard will identify what to practice next.",
            "tip": "Use a specific example and finish with the result or what you learned.",
            "trend": "Your progress trend will appear after your first completed interview.",
        }

    ordered = sorted(
        completed,
        key=lambda item: item.get("completed_at") or item["started_at"],
    )
    category_scores: dict[str, list[float]] = {}
    for interview in ordered:
        category_scores.setdefault(interview["category"], []).append(
            float(interview["overall_score"])
        )
    recommended_category = min(
        category_scores,
        key=lambda category: sum(category_scores[category]) / len(category_scores[category]),
    )
    category_average = sum(category_scores[recommended_category]) / len(
        category_scores[recommended_category]
    )

    metric_history: dict[str, list[float]] = {
        "clarity": [],
        "relevance": [],
        "answer_length": [],
        "filler_control": [],
        "speaking_pace": [],
    }

    for interview in ordered[-3:]:
        summary = interview.get("summary", {})
        for key, summary_key in (("clarity", "avg_grammar"), ("relevance", "avg_relevance")):
            value = summary.get(summary_key)
            if value is not None:
                metric_history[key].append(float(value))

        answered_count = int(summary.get("answered_count", 0) or 0)
        total_words = int(summary.get("total_words", 0) or 0)
        total_fillers = int(summary.get("total_fillers", 0) or 0)
        if answered_count > 0:
            average_words = total_words / answered_count
            if 45 <= average_words <= 140:
                length_score = 95.0
            elif 30 <= average_words < 45 or 140 < average_words <= 200:
                length_score = 82.0
            elif 15 <= average_words < 30:
                length_score = 60.0
            elif average_words > 200:
                length_score = 72.0
            else:
                length_score = 38.0
            metric_history["answer_length"].append(length_score)

        if total_words > 0:
            filler_ratio = total_fillers / total_words
            if total_fillers == 0:
                filler_score = 100.0
            elif filler_ratio <= 0.03:
                filler_score = 86.0
            elif filler_ratio <= 0.06:
                filler_score = 70.0
            elif filler_ratio <= 0.10:
                filler_score = 52.0
            else:
                filler_score = 35.0
            metric_history["filler_control"].append(filler_score)

        average_wpm = float(summary.get("avg_wpm", 0) or 0)
        if average_wpm > 0:
            if 110 <= average_wpm <= 160:
                pace_score = 95.0
            elif 90 <= average_wpm < 110 or 160 < average_wpm <= 180:
                pace_score = 80.0
            elif 70 <= average_wpm < 90 or 180 < average_wpm <= 205:
                pace_score = 62.0
            else:
                pace_score = 45.0
            metric_history["speaking_pace"].append(pace_score)

    metric_details = {
        "clarity": (
            "Answer clarity",
            "Use short, complete sentences, then close with the result or takeaway.",
        ),
        "relevance": (
            "Question relevance",
            "Address the key point in the prompt, then support it with one specific example.",
        ),
        "answer_length": (
            "Answer depth",
            "Use Situation -> Action -> Result, include an outcome, and aim for roughly 45-140 words.",
        ),
        "filler_control": (
            "Filler words",
            "Replace filler words with a brief pause before your next point.",
        ),
        "speaking_pace": (
            "Speaking pace",
            "Practice at 110-160 words per minute and pause briefly between key points.",
        ),
    }
    available_metrics = {
        metric: values for metric, values in metric_history.items() if values
    }

    if available_metrics:
        weakest_metric = min(
            available_metrics,
            key=lambda metric: sum(available_metrics[metric]) / len(available_metrics[metric]),
        )
        metric_scores = available_metrics[weakest_metric]
        average_score = sum(metric_scores) / len(metric_scores)
        if average_score < 82:
            focus, tip = metric_details[weakest_metric]
            reason = (
                f"Your recent {focus.lower()} score averaged {average_score:.0f}/100 "
                f"across {len(metric_scores)} interview(s)."
            )
            if len(metric_scores) > 1:
                change = round(metric_scores[-1] - metric_scores[-2], 1)
                if change >= 3:
                    trend = f"Improving: up {change:g} points since your previous practice."
                elif change <= -3:
                    trend = f"Needs attention: down {abs(change):g} points since your previous practice."
                else:
                    trend = "Holding steady compared with your previous practice."
            else:
                trend = "Complete another interview to see whether this skill is improving."
            return {
                "category": recommended_category,
                "focus": focus,
                "reason": reason,
                "tip": tip,
                "trend": trend,
            }

    category_history = category_scores[recommended_category][-3:]
    if category_average >= 82:
        reason = (
            "Your recent communication measures are strong. Keep building consistency in "
            f"{recommended_category} (your lowest category average is {category_average:.0f}%)."
        )
    else:
        reason = (
            f"{recommended_category} is your lowest-scoring category, averaging "
            f"{category_average:.0f}%."
        )
    if len(category_history) > 1:
        change = round(category_history[-1] - category_history[-2], 1)
        if change >= 3:
            trend = f"Improving: up {change:g} points since your previous {recommended_category} interview."
        elif change <= -3:
            trend = f"Needs attention: down {abs(change):g} points since your previous {recommended_category} interview."
        else:
            trend = "Holding steady compared with your previous interview in this category."
    else:
        trend = "Complete another interview in this category to track your progress."
    return {
        "category": recommended_category,
        "focus": "Balanced practice",
        "reason": reason,
        "tip": "Use a new example for each question and explain the action you took and its result.",
        "trend": trend,
    }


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
        "practice_recommendation": _build_practice_recommendation(completed),
        "chart": {
            "labels": chart_labels,
            "overall": chart_overall,
            "verbal": chart_verbal,
            "nonverbal": chart_nonverbal,
        },
    }
