import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

# Keep dotenv-backed production settings from sending tests to live services.
os.environ["DATABASE_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""

import numpy as np

from backend.auth import authenticate_user, register_user
from backend.questions import generate_questions
from backend.nonverbal_analyzer import (
    NonVerbalAnalyzer,
    aggregate_nonverbal_metrics,
)
from backend.verbal_analyzer import analyze_verbal_answer
from database import (
    DuplicateEmailError,
    create_user,
    get_connection,
    get_interview,
    get_user_dashboard_stats,
    init_db,
)


class FakePostgresCursor:
    def fetchone(self):
        return {"id": 42}


class FakePostgresConnection:
    def __init__(self, error=None):
        self.error = error
        self.statements = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def execute(self, query, parameters=()):
        self.statements.append((query, parameters))
        if self.error:
            raise self.error
        return FakePostgresCursor()

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeUniqueViolation(Exception):
    sqlstate = "23505"
    diag = SimpleNamespace(constraint_name="users_email_key")


class PostgreSQLConnectionTests(unittest.TestCase):
    def setUp(self):
        self.database_env = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "postgres://db.example/test",
                "MOCK_INTERVIEW_DB_PATH": "/var/data/old.db",
            },
        )
        self.database_env.start()

    def tearDown(self):
        self.database_env.stop()

    def test_postgres_connection_translates_queries_and_returns_inserted_id(self):
        connection = FakePostgresConnection()
        with patch("database.psycopg.connect", return_value=connection) as connect:
            user_id = create_user("Test User", "person@example.com", "hashed")

        self.assertEqual(user_id, 42)
        self.assertEqual(connect.call_args.args[0], "postgresql://db.example/test")
        query, parameters = connection.statements[0]
        normalized_query = " ".join(query.split())
        self.assertIn("VALUES (%s, %s, %s, %s) RETURNING id", normalized_query)
        self.assertEqual(parameters[1], "person@example.com")
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)

    def test_postgres_schema_uses_postgresql_identity_types(self):
        connection = FakePostgresConnection()
        with patch("database.psycopg.connect", return_value=connection):
            init_db()

        schema = "\n".join(query for query, _ in connection.statements)
        self.assertIn("BIGSERIAL PRIMARY KEY", schema)
        self.assertIn("user_id BIGINT NOT NULL", schema)
        self.assertNotIn("AUTOINCREMENT", schema)

    def test_postgres_duplicate_email_error_is_rolled_back_and_translated(self):
        connection = FakePostgresConnection(FakeUniqueViolation("duplicate"))
        with patch("database.psycopg.connect", return_value=connection):
            with self.assertRaises(DuplicateEmailError):
                create_user("Test User", "person@example.com", "hashed")

        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)


class AuthenticationPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "nested", "accounts.db")
        self.env_patch = patch.dict(os.environ, {"MOCK_INTERVIEW_DB_PATH": self.db_path})
        self.env_patch.start()
        init_db()

    def tearDown(self):
        self.env_patch.stop()
        self.temp_dir.cleanup()

    def test_account_remains_loginable_after_database_reinitialization(self):
        created, _, _ = register_user("Test User", "person@example.com", "secret123")

        init_db()
        authenticated, _, user = authenticate_user("PERSON@example.com", "secret123")

        self.assertTrue(created)
        self.assertTrue(authenticated)
        self.assertEqual(user["email"], "person@example.com")

    def test_duplicate_email_is_rejected_case_insensitively(self):
        first_created, _, _ = register_user("First User", "person@example.com", "secret123")
        duplicate_created, message, _ = register_user(
            "Second User", " Person@Example.com ", "secret456"
        )

        self.assertTrue(first_created)
        self.assertFalse(duplicate_created)
        self.assertIn("already exists", message)
        with get_connection() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        self.assertEqual(count, 1)

    def test_registration_rejects_password_mismatch(self):
        created, message, _ = register_user(
            "Test User",
            "person@example.com",
            "secret123",
            "different123",
        )

        self.assertFalse(created)
        self.assertEqual(message, "Passwords do not match.")

    def test_sign_out_form_post_clears_the_session(self):
        from flask import url_for

        from app import app as flask_app

        with flask_app.test_request_context():
            logout_url = url_for("handle_logout")

        with flask_app.test_client() as client:
            with client.session_transaction() as session:
                session["user_id"] = 1
            response = client.post(logout_url)

            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.headers["Location"], "/")
            with client.session_transaction() as session:
                self.assertNotIn("user_id", session)

    def test_remember_me_checkbox_creates_a_persistent_login_session(self):
        from app import app as flask_app

        created, _, _ = register_user("Test User", "person@example.com", "secret123")
        self.assertTrue(created)

        with flask_app.test_client() as client:
            login_page = client.get("/auth?mode=login")
            response = client.post(
                "/auth/login",
                data={
                    "email": "person@example.com",
                    "password": "secret123",
                    "remember_me": "1",
                },
            )

            self.assertIn(b'name="remember_me"', login_page.data)
            self.assertEqual(response.status_code, 302)
            self.assertIn("Expires=", response.headers["Set-Cookie"])
            with client.session_transaction() as session:
                self.assertTrue(session.permanent)

    def test_login_without_remember_me_uses_a_browser_session_cookie(self):
        from app import app as flask_app

        created, _, _ = register_user("Test User", "person@example.com", "secret123")
        self.assertTrue(created)

        with flask_app.test_client() as client:
            response = client.post(
                "/auth/login",
                data={"email": "person@example.com", "password": "secret123"},
            )

            self.assertEqual(response.status_code, 302)
            self.assertNotIn("Expires=", response.headers["Set-Cookie"])
            with client.session_transaction() as session:
                self.assertFalse(session.permanent)

    def test_registered_account_can_sign_out_and_sign_back_in(self):
        from app import app as flask_app

        with flask_app.test_client() as client:
            registration = client.post(
                "/auth/register",
                data={
                    "full_name": "Test User",
                    "email": "Person@Example.com",
                    "password": "secret123",
                    "confirm_password": "secret123",
                },
            )
            self.assertEqual(registration.status_code, 302)
            self.assertIn("/dashboard", registration.headers["Location"])

            client.post("/auth/logout")
            login = client.post(
                "/auth/login",
                data={
                    "email": "person@example.com",
                    "password": "secret123",
                },
            )

        self.assertEqual(login.status_code, 302)
        self.assertIn("/dashboard", login.headers["Location"])


class AdaptivePracticeRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "practice.db")
        self.env_patch = patch.dict(os.environ, {"MOCK_INTERVIEW_DB_PATH": self.db_path})
        self.env_patch.start()
        init_db()

    def tearDown(self):
        self.env_patch.stop()
        self.temp_dir.cleanup()

    def test_recommendation_prefills_setup_and_is_saved_with_interview(self):
        from app import app as flask_app

        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )

        with flask_app.test_client() as client:
            with client.session_transaction() as session:
                session["user_id"] = 1
            setup_response = client.get(
                "/setup?category=Technical%20Interview&focus=Question%20relevance"
            )
            dashboard_response = client.get("/dashboard")
            interview_response = client.post(
                "/setup",
                data={
                    "category": "Technical Interview",
                    "role": "Backend Developer",
                    "question_count": "3",
                    "mode": "Demo",
                    "practice_focus": "Question relevance",
                },
            )
            interview_page = client.get(interview_response.location)

        self.assertIn(b'value="Technical Interview" checked', setup_response.data)
        self.assertIn(b"Your practice focus:", setup_response.data)
        self.assertIn(b"Adaptive Practice", dashboard_response.data)
        self.assertIn(b"Build your baseline", dashboard_response.data)
        self.assertEqual(interview_response.status_code, 302)
        with get_connection() as conn:
            summary_json = conn.execute(
                "SELECT summary_json FROM interviews WHERE id = 1"
            ).fetchone()[0]
        summary = json.loads(summary_json)
        self.assertEqual(summary["practice_focus"], "Question relevance")
        self.assertEqual(summary["role"], "Backend Developer")
        self.assertTrue(all("role_backend_developer_" in item["id"] for item in summary["questions"]))
        self.assertTrue(summary["auto_speak_questions"])
        self.assertIn(b'"autoSpeakQuestions": true', interview_page.data)
        script_version = os.stat(
            os.path.join(flask_app.static_folder, "js", "interview.js")
        ).st_mtime_ns
        self.assertIn(
            f"/static/js/interview.js?v={script_version}".encode(),
            interview_page.data,
        )


class ResumePracticeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "resume-practice.db")
        self.env_patch = patch.dict(
            os.environ,
            {"MOCK_INTERVIEW_DB_PATH": self.db_path, "DATABASE_URL": ""},
        )
        self.env_patch.start()
        init_db()

    def tearDown(self):
        self.env_patch.stop()
        self.temp_dir.cleanup()

    def test_txt_resume_questions_use_resume_details_only(self):
        from backend.resume_interviewer import (
            extract_resume_text,
            generate_resume_questions,
        )

        resume_text = extract_resume_text(
            "resume.txt",
            (
                b"Jordan Lee\nExperience\n"
                b"Built a Python Flask inventory dashboard for a four-person team.\n"
                b"Reduced report generation time by optimizing database queries."
            ),
        )
        questions = generate_resume_questions(
            resume_text,
            count=3,
        )

        self.assertEqual(len(questions), 3)
        self.assertIn("Python Flask inventory dashboard", questions[0]["question"])
        resume_details = (
            "Built a Python Flask inventory dashboard for a four-person team",
            "Reduced report generation time by optimizing database queries",
        )
        self.assertTrue(
            all(
                any(detail in question["question"] for detail in resume_details)
                for question in questions
            )
        )
        self.assertTrue(
            all(
                keyword in resume_text.lower()
                for question in questions
                for keyword in question["keywords"]
            )
        )

    def test_docx_resume_text_is_extracted(self):
        from io import BytesIO
        from zipfile import ZipFile

        from backend.resume_interviewer import extract_resume_text

        content = BytesIO()
        document_xml = (
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/'
            b'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'
            b"Developed a reporting dashboard and improved weekly delivery time."
            b"</w:t></w:r></w:p></w:body></w:document>"
        )
        with ZipFile(content, "w") as document:
            document.writestr("word/document.xml", document_xml)

        text = extract_resume_text("resume.docx", content.getvalue())

        self.assertIn("Developed a reporting dashboard", text)

    def test_resume_upload_creates_interview_with_questions_and_auto_voice(self):
        from io import BytesIO

        from app import app as flask_app

        user_id = create_user("Resume Tester", "resume@example.com", "hashed")
        resume_content = (
            b"Jordan Lee\nExperience\n"
            b"Built a Python Flask inventory dashboard for a four-person team.\n"
            b"Reduced report generation time by optimizing database queries."
        )

        with flask_app.test_client() as client:
            with client.session_transaction() as session:
                session["user_id"] = user_id

            page = client.get("/resume-practice")
            response = client.post(
                "/resume-practice",
                data={
                    "question_count": "3",
                    "role": "Data Analyst",
                    "mode": "Live",
                    "auto_speak_questions": "1",
                    "resume": (BytesIO(resume_content), "resume.txt"),
                },
                content_type="multipart/form-data",
            )

            self.assertIn(b'name="resume"', page.data)
            self.assertIn(b'name="role"', page.data)
            self.assertIn(b'value="Data Analyst"', page.data)
            self.assertNotIn(b'name="target_role"', page.data)
            self.assertNotIn(b'name="job_description"', page.data)
            self.assertEqual(response.status_code, 302)
            interview_id = int(response.location.rsplit("/", 1)[1])
            interview_page = client.get(response.location)

        interview = get_interview(interview_id, user_id=user_id)
        self.assertEqual(interview["category"], "Resume-Based Interview")
        self.assertTrue(interview["summary"]["resume_based"])
        self.assertEqual(interview["summary"]["role"], "Data Analyst")
        self.assertTrue(interview["summary"]["auto_speak_questions"])
        self.assertEqual(len(interview["summary"]["questions"]), 3)
        resume_details = (
            "Built a Python Flask inventory dashboard for a four-person team",
            "Reduced report generation time by optimizing database queries",
        )
        self.assertTrue(
            all(
                any(
                    detail in question["question"]
                    for detail in resume_details
                )
                for question in interview["summary"]["questions"]
            )
        )
        self.assertTrue(
            all(
                "Data Analyst" in question["question"]
                for question in interview["summary"]["questions"]
            )
        )
        self.assertIn(b"Role: Data Analyst", interview_page.data)
        self.assertIn(b"Read Question Aloud", interview_page.data)
        self.assertIn(b"autoSpeakQuestions", interview_page.data)

    def test_rejects_unsupported_resume_file_types(self):
        from backend.resume_interviewer import (
            ResumeDocumentError,
            extract_resume_text,
        )

        with self.assertRaises(ResumeDocumentError):
            extract_resume_text("resume.rtf", b"Some resume content")

    def test_malformed_pdf_and_docx_return_readable_errors(self):
        from backend.resume_interviewer import (
            ResumeDocumentError,
            extract_resume_text,
        )

        for filename, content in (
            ("resume.pdf", b"not a PDF"),
            ("resume.docx", b"not a DOCX archive"),
        ):
            with self.subTest(filename=filename):
                with self.assertRaises(ResumeDocumentError):
                    extract_resume_text(filename, content)


class VerbalAnalyzerTests(unittest.TestCase):
    def test_unrelated_typed_answer_receives_a_low_verbal_score(self):
        question = "Describe how you handled a team deadline and delivered the project."
        keywords = ["team", "deadline", "planned", "divided", "tested", "delivered", "project"]
        related_answer = (
            "I planned the release with my team. We divided the work, tracked the deadline, "
            "tested each change, and delivered the project on schedule. I handled integration "
            "and raised risks early so the team could adjust."
        )
        unrelated_answer = (
            "I enjoy watching films and cooking meals with my family. On weekends I visit parks, "
            "listen to music, and read books. I like trying different recipes and talking with "
            "friends about travel and games."
        )

        related_result = analyze_verbal_answer(related_answer, 0, question, keywords)
        unrelated_result = analyze_verbal_answer(unrelated_answer, 0, question, keywords)

        self.assertEqual(unrelated_result["relevance_score"], 0.0)
        self.assertLessEqual(unrelated_result["verbal_score"], 40.0)
        self.assertGreater(
            related_result["verbal_score"],
            unrelated_result["verbal_score"] + 30.0,
        )
        self.assertIn(
            "Answer did not clearly address this question.",
            unrelated_result["feedback"]["improvements"],
        )

    def test_counts_requested_so_filler(self):
        result = analyze_verbal_answer(
            "So, I organized the work, so we delivered on schedule.",
            0,
            "Describe how you handle a team deadline.",
        )

        self.assertEqual(result["filler_details"]["so"], 2)

    def test_grammar_score_penalizes_missing_punctuation_and_lowercase_sentences(self):
        complete_answer = (
            "I planned the release with my team. We tested each change and shipped on time."
        )
        missing_punctuation = (
            "I planned the release with my team We tested each change and shipped on time"
        )
        lowercase_sentence = (
            "I planned the release with my team. we tested each change and shipped on time."
        )

        complete_result = analyze_verbal_answer(complete_answer, 0, "Describe a project.")
        missing_result = analyze_verbal_answer(missing_punctuation, 0, "Describe a project.")
        lowercase_result = analyze_verbal_answer(lowercase_sentence, 0, "Describe a project.")

        self.assertGreater(complete_result["grammar_score"], missing_result["grammar_score"])
        self.assertGreater(complete_result["grammar_score"], lowercase_result["grammar_score"])

    def test_grammar_score_penalizes_excessive_word_repetition(self):
        clear_answer = (
            "I planned the release with my team. We identified the delay early, "
            "divided the work, and tested each change. We shipped on time."
        )
        repetitive_answer = ("project " * 28) + "we did this"

        clear_result = analyze_verbal_answer(clear_answer, 0, "Describe a project.")
        repetitive_result = analyze_verbal_answer(repetitive_answer, 0, "Describe a project.")

        self.assertGreater(clear_result["grammar_score"], repetitive_result["grammar_score"])

    def test_demo_mode_returns_labeled_simulated_visual_metrics(self):
        result = aggregate_nonverbal_metrics([], mode="Demo")

        self.assertTrue(result["available"])
        self.assertIn("Simulated", result["mode"])
        self.assertIn("Demo", result["engine"])
        self.assertEqual(result["nonverbal_score"], 88.0)

    def test_mediapipe_runtime_failure_falls_back_to_opencv(self):
        class FakeMediaPipe:
            class ImageFormat:
                SRGB = 1

            @staticmethod
            def Image(**kwargs):
                return object()

        class FailingDetector:
            def detect(self, image):
                raise RuntimeError("model inference failed")

        class EmptyCascade:
            def detectMultiScale(self, *args, **kwargs):
                return []

        analyzer = NonVerbalAnalyzer()
        analyzer._initialized = True
        analyzer._engine_name = "MediaPipe + OpenCV"
        analyzer._tasks_face = FailingDetector()
        analyzer._face_cascade = EmptyCascade()

        with patch("backend.nonverbal_analyzer.mp", FakeMediaPipe):
            result = analyzer.analyze_bgr_frame(np.zeros((64, 64, 3), dtype=np.uint8))

        self.assertTrue(result["analyzed"])
        self.assertEqual(result["engine"], "OpenCV Basic Analysis")

    def test_opencv_fallback_detects_smaller_faces(self):
        class SmallFaceCascade:
            def detectMultiScale(self, image, scaleFactor, minNeighbors, minSize):
                if minSize[0] <= 24:
                    return np.array([[148, 88, 24, 24]])
                return np.empty((0, 4), dtype=int)

        analyzer = NonVerbalAnalyzer()
        analyzer._initialized = True
        analyzer._engine_name = "OpenCV Basic Analysis"
        analyzer._face_cascade = SmallFaceCascade()

        result = analyzer.analyze_bgr_frame(np.zeros((240, 320, 3), dtype=np.uint8))

        self.assertTrue(result["face_visible"])


class DashboardStatsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.db")
        self.env_patch = patch.dict(
            os.environ,
            {"MOCK_INTERVIEW_DB_PATH": self.db_path, "DATABASE_URL": ""},
        )
        self.env_patch.start()
        init_db(self.db_path)

    def tearDown(self):
        self.env_patch.stop()
        self.temp_dir.cleanup()

    def test_latest_score_uses_most_recent_completed_interview(self):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )
            conn.executemany(
                """
                INSERT INTO interviews (
                    user_id, category, mode, status, total_questions,
                    overall_score, verbal_score, nonverbal_score,
                    summary_json, started_at, completed_at
                )
                VALUES (1, 'HR Interview', 'Live', 'completed', 3, ?, 70, 0, '{}', ?, ?)
                """,
                [
                    (72, "2026-01-01 10:00:00", "2026-01-01 10:10:00"),
                    (91, "2026-01-01 09:00:00", "2026-01-01 09:30:00"),
                ],
            )

        stats = get_user_dashboard_stats(1)

        self.assertEqual(stats["latest_overall"], 72)

    def test_latest_score_is_empty_when_no_interviews_are_completed(self):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )

        self.assertIsNone(get_user_dashboard_stats(1)["latest_overall"])

    def test_interview_history_shows_owned_sessions_and_feedback_links(self):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Other User', 'other@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )
            conn.executemany(
                """
                INSERT INTO interviews (
                    user_id, category, mode, status, total_questions, overall_score,
                    verbal_score, nonverbal_score, summary_json, started_at, completed_at
                )
                VALUES (?, ?, 'Live', ?, 3, 80, 82, 0, ?, '2026-01-02 10:00:00', ?)
                """,
                [
                    (1, "HR Interview", "completed", '{"has_nonverbal": false}', "2026-01-02 10:15:00"),
                    (1, "Technical Interview", "in_progress", "{}", None),
                    (2, "Private Interview", "completed", "{}", "2026-01-02 10:15:00"),
                ],
            )

        from app import app as flask_app

        with flask_app.test_client() as client:
            with client.session_transaction() as session:
                session["user_id"] = 1
            response = client.get("/interview-history")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"HR Interview", response.data)
        self.assertIn(b"Technical Interview", response.data)
        self.assertNotIn(b"Private Interview", response.data)
        self.assertIn(b"/report/1", response.data)
        self.assertIn(b"/interview/2", response.data)

    def test_dashboard_recommends_weakest_skill_and_tracks_its_change(self):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )
            conn.executemany(
                """
                INSERT INTO interviews (
                    user_id, category, mode, status, total_questions, overall_score,
                    verbal_score, nonverbal_score, summary_json, started_at, completed_at
                )
                VALUES (1, ?, 'Live', 'completed', 3, ?, ?, 0, ?, ?, ?)
                """,
                [
                    (
                        "HR Interview",
                        78,
                        78,
                        '{"avg_grammar": 88, "avg_relevance": 72, "total_words": 150, "total_fillers": 3, "answered_count": 3, "avg_wpm": 130}',
                        "2026-01-01 10:00:00",
                        "2026-01-01 10:10:00",
                    ),
                    (
                        "Technical Interview",
                        65,
                        65,
                        '{"avg_grammar": 82, "avg_relevance": 54, "total_words": 135, "total_fillers": 3, "answered_count": 3, "avg_wpm": 125}',
                        "2026-01-02 10:00:00",
                        "2026-01-02 10:10:00",
                    ),
                ],
            )

        recommendation = get_user_dashboard_stats(1)["practice_recommendation"]

        self.assertEqual(recommendation["category"], "Technical Interview")
        self.assertEqual(recommendation["focus"], "Question relevance")
        self.assertIn("down 18 points", recommendation["trend"])

    def test_dashboard_offers_baseline_when_no_interviews_are_completed(self):
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, created_at)
                VALUES ('Test User', 'test@example.com', 'hash', '2026-01-01 00:00:00')
                """
            )

        recommendation = get_user_dashboard_stats(1)["practice_recommendation"]

        self.assertEqual(recommendation["category"], "HR Interview")
        self.assertEqual(recommendation["focus"], "Build your baseline")


class StaticAssetVersioningTests(unittest.TestCase):
    def test_stylesheet_url_includes_its_file_modification_version(self):
        from app import app as flask_app

        with flask_app.test_client() as client:
            response = client.get("/")

        stylesheet_path = os.path.join(flask_app.static_folder, "css", "style.css")
        version = os.stat(stylesheet_path).st_mtime_ns
        self.assertIn(
            f"/static/css/style.css?v={version}".encode(),
            response.data,
        )


if __name__ == "__main__":
    unittest.main()
