"""One-time migration from the local SQLite database to Supabase PostgreSQL."""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DB = Path(os.environ.get("MOCK_INTERVIEW_DB_PATH", BASE_DIR / "mock_interview.db"))
BACKUP_DB = SOURCE_DB.with_name(SOURCE_DB.name + ".backup")
sys.path.insert(0, str(BASE_DIR))


def sqlite_rows(table: str) -> list[dict]:
    with sqlite3.connect(SOURCE_DB) as source:
        source.row_factory = sqlite3.Row
        return [dict(row) for row in source.execute(f"SELECT * FROM {table}")]


def migrate(database_url: str) -> dict[str, int]:
    os.environ["DATABASE_URL"] = database_url

    from database import init_db

    init_db()

    counts = {
        "users": 0,
        "interviews": 0,
        "interview_answers": 0,
    }

    with psycopg.connect(database_url, row_factory=dict_row) as postgres:
        user_ids: dict[int, int] = {}
        for old in sqlite_rows("users"):
            existing = postgres.execute(
                "SELECT id FROM users WHERE email = %s",
                (old["email"].strip().lower(),),
            ).fetchone()
            if existing:
                new_id = int(existing["id"])
            else:
                new_id = int(
                    postgres.execute(
                        """
                        INSERT INTO users (full_name, email, password_hash, created_at)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                        """,
                        (
                            old["full_name"],
                            old["email"].strip().lower(),
                            old["password_hash"],
                            old["created_at"],
                        ),
                    ).fetchone()["id"]
                )
            user_ids[int(old["id"])] = new_id
            counts["users"] += 1

        interview_ids: dict[int, int] = {}
        for old in sqlite_rows("interviews"):
            old_user_id = int(old["user_id"])
            if old_user_id not in user_ids:
                continue
            new_id = int(
                postgres.execute(
                    """
                    INSERT INTO interviews (
                        id, user_id, category, mode, status, total_questions,
                        verbal_score, nonverbal_score, overall_score, summary_json,
                        started_at, completed_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        user_id = EXCLUDED.user_id,
                        category = EXCLUDED.category,
                        mode = EXCLUDED.mode,
                        status = EXCLUDED.status,
                        total_questions = EXCLUDED.total_questions,
                        verbal_score = EXCLUDED.verbal_score,
                        nonverbal_score = EXCLUDED.nonverbal_score,
                        overall_score = EXCLUDED.overall_score,
                        summary_json = EXCLUDED.summary_json,
                        started_at = EXCLUDED.started_at,
                        completed_at = EXCLUDED.completed_at
                    RETURNING id
                    """,
                    (
                        old["id"],
                        user_ids[old_user_id],
                        old["category"],
                        old["mode"],
                        old["status"],
                        old["total_questions"],
                        old["verbal_score"],
                        old["nonverbal_score"],
                        old["overall_score"],
                        old["summary_json"],
                        old["started_at"],
                        old["completed_at"],
                    ),
                ).fetchone()["id"]
            )
            interview_ids[int(old["id"])] = new_id
            counts["interviews"] += 1

        for old in sqlite_rows("interview_answers"):
            old_interview_id = int(old["interview_id"])
            if old_interview_id not in interview_ids:
                continue
            postgres.execute(
                """
                INSERT INTO interview_answers (
                    interview_id, question_index, question_text, expected_keywords_json,
                    transcript, duration_seconds, word_count, wpm, filler_count,
                    filler_details_json, grammar_score, relevance_score, verbal_score,
                    nonverbal_metrics_json, feedback_json, created_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (interview_id, question_index) DO UPDATE SET
                    question_text = EXCLUDED.question_text,
                    expected_keywords_json = EXCLUDED.expected_keywords_json,
                    transcript = EXCLUDED.transcript,
                    duration_seconds = EXCLUDED.duration_seconds,
                    word_count = EXCLUDED.word_count,
                    wpm = EXCLUDED.wpm,
                    filler_count = EXCLUDED.filler_count,
                    filler_details_json = EXCLUDED.filler_details_json,
                    grammar_score = EXCLUDED.grammar_score,
                    relevance_score = EXCLUDED.relevance_score,
                    verbal_score = EXCLUDED.verbal_score,
                    nonverbal_metrics_json = EXCLUDED.nonverbal_metrics_json,
                    feedback_json = EXCLUDED.feedback_json,
                    created_at = EXCLUDED.created_at
                """,
                (
                    interview_ids[old_interview_id],
                    old["question_index"],
                    old["question_text"],
                    old["expected_keywords_json"],
                    old["transcript"],
                    old["duration_seconds"],
                    old["word_count"],
                    old["wpm"],
                    old["filler_count"],
                    old["filler_details_json"],
                    old["grammar_score"],
                    old["relevance_score"],
                    old["verbal_score"],
                    old["nonverbal_metrics_json"],
                    old["feedback_json"],
                    old["created_at"],
                ),
            )
            counts["interview_answers"] += 1

        postgres.execute(
            "SELECT setval(pg_get_serial_sequence('users', 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM users"
        )
        postgres.execute(
            "SELECT setval(pg_get_serial_sequence('interviews', 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM interviews"
        )
        postgres.execute(
            "SELECT setval(pg_get_serial_sequence('interview_answers', 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM interview_answers"
        )

    return counts


def main() -> int:
    if not SOURCE_DB.exists():
        print(f"Source SQLite database not found: {SOURCE_DB}", file=sys.stderr)
        return 1
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is required", file=sys.stderr)
        return 1

    counts = migrate(database_url)
    if BACKUP_DB.exists():
        BACKUP_DB.unlink()
    SOURCE_DB.rename(BACKUP_DB)
    print(
        "Migration complete: "
        f"{counts['users']} users, "
        f"{counts['interviews']} interviews, "
        f"{counts['interview_answers']} answers"
    )
    print(f"SQLite backup: {BACKUP_DB}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
