import json
import os
import unittest
from unittest.mock import patch

from backend.gemini_questions import (
    DEFAULT_GEMINI_MODEL,
    GeminiQuestionError,
    generate_gemini_questions,
)
from backend.question_generation import generate_interview_questions


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.content


class GeminiQuestionTests(unittest.TestCase):
    def test_generates_questions_in_the_interview_schema(self):
        generated = {
            "questions": [
                {
                    "question": "How did you solve a difficult problem?",
                    "tip": "Explain the challenge and your actions.",
                    "keywords": ["Problem", "Actions", "Result"],
                    "sample_demo_answer": "I investigated the issue and tested a fix.",
                },
                {
                    "question": "How do you collaborate with a team?",
                    "tip": "Give a specific example.",
                    "keywords": ["Team", "Communication", "Outcome"],
                    "sample_demo_answer": "I clarify the goal and share progress.",
                },
            ]
        }
        api_response = json.dumps(
            {
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(generated)}]}}
                ]
            }
        ).encode()
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": DEFAULT_GEMINI_MODEL},
        ), patch(
            "backend.gemini_questions.urlopen",
            return_value=FakeResponse(api_response),
        ) as urlopen:
            questions = generate_gemini_questions("HR Interview", 2, "Software Engineer")

        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["question_index"], 0)
        self.assertEqual(questions[0]["id"], "gemini_1")
        self.assertEqual(questions[0]["keywords"], ["problem", "actions", "result"])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        body = json.loads(request.data)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")

    def test_rejects_wrong_question_count(self):
        api_response = json.dumps(
            {
                "candidates": [
                    {"content": {"parts": [{"text": '{"questions": []}'}]}}
                ]
            }
        ).encode()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch(
            "backend.gemini_questions.urlopen",
            return_value=FakeResponse(api_response),
        ):
            with self.assertRaises(GeminiQuestionError):
                generate_gemini_questions("HR Interview", 2, "Software Engineer")

    def test_resume_text_is_not_sent_without_explicit_opt_in(self):
        resume_text = (
            "Built a reporting dashboard and improved weekly delivery time."
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch(
            "backend.question_generation.generate_gemini_questions"
        ) as gemini:
            questions, source, failed = generate_interview_questions(
                category="Resume-Based Interview",
                count=3,
                role="Software Engineer",
                resume_text=resume_text,
                allow_resume_with_gemini=False,
            )

        self.assertEqual(source, "resume_fallback")
        self.assertFalse(failed)
        self.assertEqual(len(questions), 3)
        gemini.assert_not_called()

    def test_uses_local_questions_if_gemini_request_fails(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch(
            "backend.question_generation.generate_gemini_questions",
            side_effect=GeminiQuestionError("unavailable"),
        ):
            questions, source, failed = generate_interview_questions(
                category="HR Interview",
                count=3,
                role="Software Engineer",
            )

        self.assertEqual(source, "question_bank")
        self.assertTrue(failed)
        self.assertEqual(len(questions), 3)


if __name__ == "__main__":
    unittest.main()
