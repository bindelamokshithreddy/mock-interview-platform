"""Rule-based local verbal communication analyzer (no paid APIs required)."""

from __future__ import annotations

from collections import Counter
import re
from typing import Any

SINGLE_FILLERS = [
    "um",
    "uh",
    "er",
    "ah",
    "like",
    "basically",
    "actually",
    "literally",
    "so",
]

PHRASE_FILLERS = [
    "you know",
    "i mean",
    "kind of",
    "sort of",
]

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "could",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her",
    "his", "how", "i", "if", "in", "into", "is", "it", "its", "me", "my",
    "of", "on", "or", "our", "out", "she", "so", "that", "the", "their",
    "them", "there", "these", "they", "this", "to", "up", "us", "was", "we",
    "were", "what", "when", "where", "which", "who", "why", "will", "with",
    "would", "you", "your",
}


def _tokenize_words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z']+", text.lower())


def _stem_token(word: str) -> str:
    """Lightweight suffix normalization for keyword overlap matching."""
    for suffix in ("ingly", "edly", "ing", "ied", "ies", "ed", "ly", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def analyze_verbal_answer(
    transcript: str,
    duration_seconds: float,
    question_text: str,
    expected_keywords: list[str] | None = None,
) -> dict[str, Any]:
    """Analyze spoken or typed interview answer for pacing, fillers, clarity, and relevance."""
    clean_text = (transcript or "").strip()
    words = _tokenize_words(clean_text)
    word_count = len(words)

    if word_count == 0:
        return {
            "word_count": 0,
            "wpm": 0.0,
            "wpm_evaluated": False,
            "pacing_label": "No response recorded",
            "filler_count": 0,
            "filler_details": {},
            "length_score": 0.0,
            "pacing_score": 0.0,
            "filler_score": 0.0,
            "grammar_score": 0.0,
            "relevance_score": 0.0,
            "verbal_score": 0.0,
            "matched_keywords": [],
            "feedback": {
                "strengths": [],
                "improvements": ["No spoken or typed answer was submitted for this question."],
                "suggestions": [
                    "Record an answer with your microphone or type a structured response before moving on."
                ],
            },
        }

    # 1. Speaking speed (WPM)
    wpm_evaluated = duration_seconds >= 3.0
    if wpm_evaluated:
        wpm = round(word_count / (duration_seconds / 60.0), 1)
        if 110 <= wpm <= 160:
            pacing_score = 95.0
            pacing_label = "Well-paced"
        elif 90 <= wpm < 110 or 160 < wpm <= 180:
            pacing_score = 80.0
            pacing_label = "Slightly slow" if wpm < 110 else "Slightly fast"
        elif 70 <= wpm < 90 or 180 < wpm <= 205:
            pacing_score = 62.0
            pacing_label = "Too slow" if wpm < 90 else "Too fast"
        else:
            pacing_score = 45.0
            pacing_label = "Very slow" if wpm < 70 else "Very fast"
    else:
        wpm = 0.0
        pacing_score = 75.0
        pacing_label = "Untimed / typed response"

    # 2. Filler words
    lowered = clean_text.lower()
    filler_details: dict[str, int] = {}
    for phrase in PHRASE_FILLERS:
        matches = re.findall(rf"\b{re.escape(phrase)}\b", lowered)
        if matches:
            filler_details[phrase] = len(matches)
    for token in SINGLE_FILLERS:
        matches = re.findall(rf"\b{re.escape(token)}\b", lowered)
        if matches:
            filler_details[token] = len(matches)

    filler_count = sum(filler_details.values())
    filler_ratio = filler_count / max(1, word_count)
    if filler_count == 0:
        filler_score = 100.0
    elif filler_ratio <= 0.03:
        filler_score = 86.0
    elif filler_ratio <= 0.06:
        filler_score = 70.0
    elif filler_ratio <= 0.10:
        filler_score = 52.0
    else:
        filler_score = 35.0

    # 3. Answer length
    if 45 <= word_count <= 140:
        length_score = 95.0
        length_label = "Ideal detail"
    elif 30 <= word_count < 45 or 140 < word_count <= 200:
        length_score = 82.0
        length_label = "Slightly brief" if word_count < 45 else "Detailed"
    elif 15 <= word_count < 30:
        length_score = 60.0
        length_label = "Short"
    elif word_count > 200:
        length_score = 72.0
        length_label = "Quite long"
    else:
        length_score = 38.0
        length_label = "Too brief"

    # 4. Basic grammar & clarity heuristics
    sentences = [s.strip() for s in re.split(r"[.!?]+", clean_text) if s.strip()]
    sentence_count = max(1, len(sentences))
    avg_sentence_len = word_count / sentence_count
    unique_ratio = len(set(words)) / max(1, word_count)
    repeated_pairs = sum(1 for i in range(len(words) - 1) if words[i] == words[i + 1])
    lowercase_sentence_starts = len(re.findall(r"(?<=[.!?])\s+[a-z]", clean_text))
    missing_terminal_punctuation = (
        word_count >= 12 and re.search(r"[.!?][\"')\]]?\s*$", clean_text) is None
    )
    content_words = [
        word for word in words if word not in STOPWORDS and word not in SINGLE_FILLERS
    ]
    content_counts = Counter(content_words)
    repeated_content_count = sum(count - 1 for count in content_counts.values() if count > 1)
    repetition_ratio = repeated_content_count / max(1, len(content_words))

    grammar_score = 85.0
    if word_count < 12:
        grammar_score -= 22.0
    if avg_sentence_len > 36:
        grammar_score -= 12.0
    elif avg_sentence_len < 5 and word_count >= 15:
        grammar_score -= 10.0
    if unique_ratio < 0.42 and word_count >= 25:
        grammar_score -= 12.0
    if repeated_pairs > 0:
        grammar_score -= min(18.0, repeated_pairs * 6.0)
    if clean_text[0].islower():
        grammar_score -= 4.0
    if lowercase_sentence_starts:
        grammar_score -= min(9.0, lowercase_sentence_starts * 3.0)
    if missing_terminal_punctuation:
        grammar_score -= 4.0
    if word_count >= 25 and repetition_ratio >= 0.35:
        grammar_score -= 10.0
    elif word_count >= 25 and repetition_ratio >= 0.22:
        grammar_score -= 5.0
    grammar_score = max(25.0, min(100.0, grammar_score))

    # 5. Relevance against question & expected topic keywords
    expected = [kw.lower() for kw in (expected_keywords or [])]
    expected_terms = [
        _stem_token(term)
        for keyword in expected
        for term in _tokenize_words(keyword)
        if term not in STOPWORDS and term not in SINGLE_FILLERS and len(term) > 3
    ]
    question_terms = [
        t for t in _tokenize_words(question_text) if t not in STOPWORDS and len(t) > 3
    ]
    target_terms = list(dict.fromkeys(expected_terms or question_terms))
    answer_stems = {_stem_token(w) for w in words}
    matched_keywords = [
        kw for kw in expected if kw in words or _stem_token(kw) in answer_stems
    ]
    matched_terms = [term for term in target_terms if term in answer_stems]

    if target_terms:
        coverage = len(matched_terms) / max(3, min(len(target_terms), 6))
        relevance_score = min(100.0, coverage * 100.0)
    else:
        relevance_score = 0.0

    if word_count < 12:
        relevance_score = min(relevance_score, 48.0)

    verbal_score = round(
        0.18 * pacing_score
        + 0.14 * filler_score
        + 0.12 * length_score
        + 0.16 * grammar_score
        + 0.40 * relevance_score,
        2,
    )
    if relevance_score < 15:
        verbal_score = min(verbal_score, 40.0)
    elif relevance_score < 35:
        verbal_score = min(verbal_score, 55.0)
    verbal_score = round(verbal_score, 1)

    strengths: list[str] = []
    improvements: list[str] = []
    suggestions: list[str] = []

    if wpm_evaluated:
        if 110 <= wpm <= 160:
            strengths.append(f"Clear speaking pace ({wpm} WPM), easy for interviewers to follow.")
        elif wpm < 110:
            improvements.append(f"Speaking speed was relatively slow ({wpm} WPM).")
            suggestions.append("Aim for 115-150 WPM by connecting key points with shorter pauses.")
        else:
            improvements.append(f"Speaking speed was fast ({wpm} WPM).")
            suggestions.append("Pause briefly after key points so interviewers can absorb your examples.")

    if filler_count == 0:
        strengths.append("Zero detected filler words — your phrasing sounded direct.")
    elif filler_count <= 2:
        strengths.append(f"Low filler word usage ({filler_count} detected).")
    else:
        top_fillers = ", ".join(
            f"'{k}' ({v}x)" for k, v in sorted(filler_details.items(), key=lambda x: -x[1])[:3]
        )
        improvements.append(f"Used {filler_count} filler words ({top_fillers}).")
        suggestions.append("Replace filler words with a silent one-second pause while gathering your thought.")

    if 40 <= word_count <= 150:
        strengths.append(f"Well-sized answer length ({word_count} words, {length_label.lower()}).")
    elif word_count < 40:
        improvements.append(f"Answer was brief ({word_count} words) and could use a concrete example.")
        suggestions.append("Expand your answer using Situation -> Action -> Result so you give enough evidence.")
    else:
        suggestions.append("Keep answers focused around 60-130 words so your main takeaway stands out.")

    if relevance_score >= 72:
        strengths.append("Strong relevance to the question prompt.")
    elif relevance_score < 35:
        improvements.append("Answer did not clearly address this question.")
        suggestions.append(
            "Respond to the question directly and support your answer with a relevant example."
        )
    else:
        improvements.append("Could connect more directly to the core concepts asked in the question.")
        if expected:
            suggestions.append(f"Try weaving in key ideas such as: {', '.join(expected[:4])}.")

    if grammar_score >= 78:
        strengths.append("Clear sentence flow and readable structure.")
    else:
        improvements.append("Sentence clarity or repetition reduced overall polish.")
        suggestions.append("Use short, complete sentences and avoid repeating the same phrase back-to-back.")

    return {
        "word_count": word_count,
        "wpm": wpm,
        "wpm_evaluated": wpm_evaluated,
        "pacing_label": pacing_label,
        "filler_count": filler_count,
        "filler_details": filler_details,
        "length_score": round(length_score, 1),
        "pacing_score": round(pacing_score, 1),
        "filler_score": round(filler_score, 1),
        "grammar_score": round(grammar_score, 1),
        "relevance_score": round(relevance_score, 1),
        "verbal_score": verbal_score,
        "matched_keywords": matched_keywords,
        "feedback": {
            "strengths": strengths,
            "improvements": improvements,
            "suggestions": suggestions,
        },
    }
