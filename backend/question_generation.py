"""Question generation with Gemini and curated local fallbacks."""

from __future__ import annotations

import logging
import os
from typing import Any

from backend.gemini_questions import GeminiQuestionError, generate_gemini_questions
from backend.questions import generate_questions
from backend.resume_interviewer import generate_resume_questions

logger = logging.getLogger(__name__)


def generate_interview_questions(
    category: str,
    count: int,
    role: str,
    practice_focus: str = "",
    resume_text: str | None = None,
    allow_resume_with_gemini: bool = False,
) -> tuple[list[dict[str, Any]], str, bool]:
    """Generate questions and fall back locally if Gemini is unavailable.

    Resume text is sent to Gemini only when the user explicitly opts in.
    """
    should_use_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip()) and (
        resume_text is None or allow_resume_with_gemini
    )
    if should_use_gemini:
        try:
            questions = generate_gemini_questions(
                category=category,
                count=count,
                role=role,
                practice_focus=practice_focus,
                resume_text=resume_text,
            )
            return questions, "gemini", False
        except GeminiQuestionError as error:
            logger.warning(
                "Gemini question generation failed; using local questions: %s",
                error,
            )
            gemini_failed = True
    else:
        gemini_failed = False

    if resume_text is not None:
        questions = generate_resume_questions(resume_text, count=count, role=role)
        return questions, "resume_fallback", gemini_failed

    return generate_questions(category, count=count, role=role), "question_bank", gemini_failed
