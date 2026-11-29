"""Resume text extraction and locally generated interview questions."""

from __future__ import annotations

import os
import re
from io import BytesIO
from typing import Any
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_RESUME_BYTES = 5 * 1024 * 1024
_SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}
_ACTION_VERBS = re.compile(
    r"\b(built|created|designed|developed|implemented|improved|launched|led|"
    r"managed|optimized|reduced|delivered|analyzed|engineered|deployed)\b",
    re.IGNORECASE,
)
_CONTACT_DETAILS = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|https?://|www\.|\+?\d[\d\s().-]{8,})",
    re.IGNORECASE,
)
_STOP_WORDS = {
    "about", "after", "also", "and", "are", "been", "before", "being", "but",
    "for", "from", "have", "into", "its", "more", "most", "over", "that",
    "the", "their", "then", "there", "these", "they", "this", "through", "was",
    "were", "what", "when", "where", "which", "while", "with", "your",
}


class ResumeDocumentError(ValueError):
    """Raised when an uploaded resume cannot be safely read or used."""


def extract_resume_text(filename: str, content: bytes) -> str:
    """Extract readable text from a supported resume without saving the file."""
    extension = os.path.splitext(filename or "")[1].lower()
    if extension not in _SUPPORTED_EXTENSIONS:
        raise ResumeDocumentError("Upload a PDF, DOCX, or TXT resume.")
    if not content:
        raise ResumeDocumentError("The uploaded resume is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise ResumeDocumentError("Resume files must be 5 MB or smaller.")

    try:
        if extension == ".txt":
            raw_text = content.decode("utf-8-sig")
        elif extension == ".pdf":
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise ResumeDocumentError("Password-protected PDFs are not supported.")
            if len(reader.pages) > 30:
                raise ResumeDocumentError("PDF resumes must have 30 pages or fewer.")
            raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            with ZipFile(BytesIO(content)) as document:
                document_info = document.getinfo("word/document.xml")
                if document_info.file_size > MAX_RESUME_BYTES:
                    raise ResumeDocumentError("The DOCX document content is too large to read.")
                document_xml_content = document.read("word/document.xml")
            if (
                b"<!DOCTYPE" in document_xml_content.upper()
                or b"<!ENTITY" in document_xml_content.upper()
            ):
                raise ResumeDocumentError("Embedded XML declarations are not supported.")
            document_xml = ElementTree.fromstring(document_xml_content)
            namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            paragraphs = [
                "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                for paragraph in document_xml.findall(".//w:p", namespace)
            ]
            raw_text = "\n".join(paragraphs)
    except ResumeDocumentError:
        raise
    except UnicodeDecodeError as error:
        raise ResumeDocumentError("The TXT resume must use UTF-8 encoding.") from error
    except (
        BadZipFile,
        ElementTree.ParseError,
        KeyError,
        OSError,
        PdfReadError,
        ValueError,
    ) as error:
        raise ResumeDocumentError(
            "The resume could not be read. Try exporting it again as PDF, DOCX, or UTF-8 TXT."
        ) from error

    lines = [
        re.sub(r"\s+", " ", line).strip(" \t•*-")
        for line in raw_text.replace("\x00", "").splitlines()
    ]
    text = "\n".join(line for line in lines if line)
    if len(text) < 40:
        raise ResumeDocumentError(
            "Not enough readable text was found. Use a text-based resume rather than a scanned image."
        )
    return text[:50_000]


def generate_resume_questions(
    resume_text: str,
    count: int = 3,
    role: str | None = None,
) -> list[dict[str, Any]]:
    """Build resume-grounded interview questions for an optional target role."""
    details = _resume_details(resume_text)
    if not details:
        raise ResumeDocumentError(
            "No experience or project details could be identified in this resume."
        )

    safe_count = max(1, min(int(count), 5))
    if role:
        question_templates = [
            lambda detail: (
                f'Your resume mentions "{detail}". What was your contribution and outcome, '
                f'and how does it prepare you for a {role} role?'
            ),
            lambda detail: (
                f'For a {role} role, what was the most challenging part of "{detail}", '
                "and how did you address it?"
            ),
            lambda detail: (
                f'How did you measure the success of "{detail}", what would you improve, '
                f'and how does that experience relate to a {role} role?'
            ),
            lambda detail: (
                f'Which skills from "{detail}" would help you succeed as a {role}, '
                "and how did you use them?"
            ),
            lambda detail: (
                f'What would you improve if you revisited "{detail}" for a {role} role?'
            ),
        ]
    else:
        question_templates = [
            lambda detail: (
                f'Your resume mentions "{detail}". What was your contribution and the outcome?'
            ),
            lambda detail: (
                f'What was the most challenging part of "{detail}", and how did you address it?'
            ),
            lambda detail: (
                f'How did you measure the success of "{detail}", and what would you improve?'
            ),
            lambda detail: (
                f'What skills did you use to accomplish "{detail}"?'
            ),
            lambda detail: (
                f'What would you improve if you revisited "{detail}"?'
            ),
        ]

    questions = []
    for index in range(safe_count):
        detail = details[index % len(details)]
        tip = (
            "Explain your specific contribution, the challenge, the actions you took, and the result."
            if not role
            else (
                f"Explain your contribution, actions, and result, then connect the "
                f"experience to the {role} role."
            )
        )
        questions.append(
            {
                "question_index": index,
                "id": f"resume_{index + 1}",
                "question": question_templates[index % len(question_templates)](detail),
                "tip": tip,
                "keywords": _keywords(detail)[:12],
                "sample_demo_answer": (
                    "A strong answer would describe your personal contribution, the challenge, "
                    "the action you took, and a clear outcome."
                ),
            }
        )
    return questions


def _resume_details(resume_text: str) -> list[str]:
    candidates: list[str] = []
    fallback: list[str] = []
    parts = re.split(r"[\r\n]+|(?<=[.!?])\s+", resume_text)
    for part in parts:
        detail = re.sub(r"^[\s•\-*|]+", "", part).strip()
        words = detail.split()
        if len(words) < 5 or _CONTACT_DETAILS.search(detail):
            continue
        detail = " ".join(words[:28]).rstrip(".,;:")
        if _ACTION_VERBS.search(detail):
            candidates.append(detail)
        else:
            fallback.append(detail)

    return list(dict.fromkeys((candidates + fallback)[:10]))


def _keywords(text: str) -> list[str]:
    terms = re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{2,}", text)
    return list(
        dict.fromkeys(
            term.lower().strip(".-")
            for term in terms
            if term.lower().strip(".-") not in _STOP_WORDS
        )
    )
