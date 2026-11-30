"""Flask application entry point for the AI-Powered Mock Interview Platform."""

from __future__ import annotations

import json
import os
from datetime import timedelta
from typing import Any

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge
from dotenv import load_dotenv

from backend.auth import (
    authenticate_user,
    get_current_user,
    login_required,
    register_user,
)
from backend.nonverbal_analyzer import DISCLAIMER as NONVERBAL_DISCLAIMER
from backend.nonverbal_analyzer import aggregate_nonverbal_metrics, analyzer as nv_analyzer
from backend.question_generation import generate_interview_questions
from backend.questions import CATEGORIES, ROLES
from backend.resume_interviewer import (
    MAX_RESUME_BYTES,
    ResumeDocumentError,
    extract_resume_text,
)
from backend.verbal_analyzer import analyze_verbal_answer
from database import (
    complete_interview,
    create_interview,
    get_connection,
    get_interview,
    get_interview_answers,
    get_user_dashboard_stats,
    get_user_interviews,
    init_db,
    save_answer,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
PRACTICE_FOCUSES = {
    "Build your baseline",
    "Answer clarity",
    "Question relevance",
    "Answer depth",
    "Filler words",
    "Speaking pace",
    "Balanced practice",
}

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(32)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
app.config["MAX_CONTENT_LENGTH"] = MAX_RESUME_BYTES + 256 * 1024
app.config["GEMINI_API_ENABLED"] = bool(os.environ.get("GEMINI_API_KEY", "").strip())

# Ensure uploads/models directories and SQLite database exist automatically.
os.makedirs(os.path.join(BASE_DIR, "uploads"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "models"), exist_ok=True)
init_db()


@app.errorhandler(RequestEntityTooLarge)
def handle_oversized_request(error: RequestEntityTooLarge) -> Any:
    if request.path == "/resume-practice":
        flash("The resume upload exceeds the 5 MB limit.", "error")
        return redirect(url_for("resume_practice"))
    return error


@app.context_processor
def inject_user() -> dict[str, Any]:
    """Expose the active user to all Jinja templates."""
    return {
        "current_user": get_current_user(),
        "asset_version": asset_version,
    }


def asset_version(filename: str) -> int:
    return os.stat(os.path.join(BASE_DIR, "static", filename)).st_mtime_ns


@app.route("/")
def index() -> Any:
    """Landing page introducing the platform."""
    return render_template("index.html")


@app.route("/auth")
def auth_page() -> Any:
    """Render login / registration page."""
    if get_current_user():
        return redirect(url_for("dashboard"))
    mode = request.args.get("mode", "login")
    if mode not in ("login", "register"):
        mode = "login"
    next_url = request.args.get("next", "")
    if not next_url.startswith("/"):
        next_url = ""
    return render_template("auth.html", mode=mode, next_url=next_url)


@app.route("/auth/register", methods=["POST"])
def handle_register() -> Any:
    """Register a new student account and start their session."""
    full_name = request.form.get("full_name", "")
    email = request.form.get("email", "")
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    ok, message, user_id = register_user(full_name, email, password, confirm_password)
    if not ok or user_id is None:
        flash(message, "error")
        return redirect(url_for("auth_page", mode="register"))

    session["user_id"] = user_id
    session.permanent = True
    flash("Welcome! Your account has been created.", "success")
    next_url = request.args.get("next") or url_for("dashboard")
    if not next_url.startswith("/"):
        next_url = url_for("dashboard")
    return redirect(next_url)


@app.route("/auth/login", methods=["POST"])
def handle_login() -> Any:
    """Authenticate an existing user and redirect to dashboard."""
    email = request.form.get("email", "")
    password = request.form.get("password", "")
    remember_me = request.form.get("remember_me") == "1"

    ok, message, user = authenticate_user(email, password)
    if not ok or user is None:
        flash(message, "error")
        return redirect(url_for("auth_page", mode="login"))

    session["user_id"] = user["id"]
    session.permanent = remember_me
    flash(f"Welcome back, {user['full_name']}!", "success")
    next_url = request.args.get("next") or url_for("dashboard")
    if not next_url.startswith("/"):
        next_url = url_for("dashboard")
    return redirect(next_url)


@app.route("/auth/logout", methods=["POST"])
@app.route("/logout", methods=["GET", "POST"])
def handle_logout() -> Any:
    """Sign the user out cleanly."""
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard() -> Any:
    """Show interview stats, performance chart, and past sessions."""
    user = get_current_user()
    assert user is not None
    stats = get_user_dashboard_stats(user["id"])
    return render_template("dashboard.html", stats=stats)


@app.route("/interview-history")
@login_required
def interview_history_page() -> Any:
    """Show all of the current user's interview sessions and feedback links."""
    user = get_current_user()
    assert user is not None
    interviews = get_user_interviews(user["id"])
    return render_template("interview_history.html", interviews=interviews)


@app.route("/resume-practice", methods=["GET", "POST"])
@login_required
def resume_practice() -> Any:
    """Create an interview using details extracted from an uploaded resume."""
    user = get_current_user()
    assert user is not None

    if request.method == "GET":
        selected_role = request.args.get("role", "Software Engineer")
        if selected_role not in ROLES:
            selected_role = "Software Engineer"
        return render_template(
            "resume_setup.html",
            roles=ROLES,
            selected_role=selected_role,
        )

    resume_file = request.files.get("resume")
    if resume_file is None or not resume_file.filename:
        flash("Choose a PDF, DOCX, or TXT resume to continue.", "error")
        return redirect(url_for("resume_practice"))
    resume_content = resume_file.stream.read(MAX_RESUME_BYTES + 1)
    if len(resume_content) > MAX_RESUME_BYTES:
        flash("Resume files must be 5 MB or smaller.", "error")
        return redirect(url_for("resume_practice"))

    try:
        question_count = int(request.form.get("question_count", "3"))
    except ValueError:
        question_count = 3
    if question_count not in (3, 4, 5):
        question_count = 3

    try:
        resume_text = extract_resume_text(resume_file.filename, resume_content)
        role = request.form.get("role", "Software Engineer")
        if role not in ROLES:
            role = "Software Engineer"
        questions, question_source, gemini_failed = generate_interview_questions(
            category="Resume-Based Interview",
            count=question_count,
            role=role,
            practice_focus="Resume-based practice",
            resume_text=resume_text,
            allow_resume_with_gemini=request.form.get("send_resume_to_gemini") == "1",
        )
    except ResumeDocumentError as error:
        flash(str(error), "error")
        return redirect(url_for("resume_practice"))
    if gemini_failed:
        flash(
            "Gemini is unavailable right now, so built-in resume questions were used.",
            "info",
        )

    mode = request.form.get("mode", "Live")
    if mode not in ("Live", "Demo"):
        mode = "Live"
    auto_speak_questions = request.form.get("auto_speak_questions") == "1"
    interview_id = create_interview(
        user_id=user["id"],
        category="Resume-Based Interview",
        total_questions=len(questions),
        mode=mode,
    )
    with get_connection() as conn:
        conn.execute(
            "UPDATE interviews SET summary_json = ? WHERE id = ?",
            (
                json.dumps(
                    {
                        "questions": questions,
                        "role": role,
                        "practice_focus": "Resume-based practice",
                        "resume_based": True,
                        "question_source": question_source,
                        "auto_speak_questions": auto_speak_questions,
                    }
                ),
                interview_id,
            ),
        )
    return redirect(url_for("interview_page", interview_id=interview_id))


@app.route("/setup", methods=["GET", "POST"])
@login_required
def setup_page() -> Any:
    """Module 2: Select interview category and create a new practice session."""
    user = get_current_user()
    assert user is not None

    if request.method == "POST":
        category = request.form.get("category", "General Interview")
        if category not in CATEGORIES:
            category = "General Interview"
        role = request.form.get("role", "")
        if role not in ROLES:
            role = "Software Engineer"
        practice_focus = request.form.get("practice_focus", "")
        if practice_focus not in PRACTICE_FOCUSES:
            practice_focus = ""
        try:
            question_count = int(request.form.get("question_count", "3"))
        except ValueError:
            question_count = 3
        question_count = max(1, min(5, question_count))

        mode = request.form.get("mode", "Live")
        if mode not in ("Live", "Demo"):
            mode = "Live"

        questions, question_source, gemini_failed = generate_interview_questions(
            category=category,
            count=question_count,
            role=role,
            practice_focus=practice_focus,
        )
        if gemini_failed:
            flash(
                "Gemini is unavailable right now, so built-in interview questions were used.",
                "info",
            )
        interview_id = create_interview(
            user_id=user["id"],
            category=category,
            total_questions=len(questions),
            mode=mode,
        )
        with get_connection() as conn:
            conn.execute(
                "UPDATE interviews SET summary_json = ? WHERE id = ?",
                (
                    json.dumps(
                        {
                            "questions": questions,
                            "role": role,
                            "practice_focus": practice_focus,
                            "question_source": question_source,
                            "auto_speak_questions": True,
                        }
                    ),
                    interview_id,
                ),
            )
        return redirect(url_for("interview_page", interview_id=interview_id))

    selected_category = request.args.get("category", "HR Interview")
    if selected_category not in CATEGORIES:
        selected_category = "HR Interview"
    selected_role = request.args.get("role", "Software Engineer")
    if selected_role not in ROLES:
        selected_role = "Software Engineer"
    practice_focus = request.args.get("focus", "")
    if practice_focus not in PRACTICE_FOCUSES:
        practice_focus = ""
    return render_template(
        "setup.html",
        categories=CATEGORIES,
        roles=ROLES,
        selected_category=selected_category,
        selected_role=selected_role,
        practice_focus=practice_focus,
    )


@app.route("/interview/<int:interview_id>")
@login_required
def interview_page(interview_id: int) -> Any:
    """Module 3: Mock interview room with one question at a time, mic, and webcam."""
    user = get_current_user()
    assert user is not None
    interview = get_interview(interview_id, user_id=user["id"])
    if not interview:
        flash("Interview session not found.", "error")
        return redirect(url_for("dashboard"))

    if interview["status"] == "completed":
        return redirect(url_for("report_page", interview_id=interview_id))

    questions = interview.get("summary", {}).get("questions", [])
    existing_answers = {
        ans["question_index"]: ans for ans in get_interview_answers(interview_id)
    }

    return render_template(
        "interview.html",
        interview=interview,
        questions=questions,
        existing_answers=existing_answers,
        nonverbal_engine=nv_analyzer.engine_name,
        nonverbal_disclaimer=NONVERBAL_DISCLAIMER,
        selected_role=interview.get("summary", {}).get("role", ""),
        practice_focus=interview.get("summary", {}).get("practice_focus", ""),
        auto_speak_questions=bool(
            interview.get("summary", {}).get("auto_speak_questions", True)
        ),
    )


@app.route("/api/interview/<int:interview_id>/analyze-frame", methods=["POST"])
@login_required
def api_analyze_frame(interview_id: int) -> Any:
    """Analyze a sampled webcam frame via OpenCV/MediaPipe without saving raw images."""
    user = get_current_user()
    assert user is not None
    interview = get_interview(interview_id, user_id=user["id"])
    if not interview:
        return jsonify({"error": "Interview not found."}), 404

    payload = request.get_json(silent=True) or {}
    image_data = payload.get("image", "")
    result = nv_analyzer.analyze_frame_base64(image_data)
    return jsonify(result)


@app.route("/api/interview/<int:interview_id>/submit-answer", methods=["POST"])
@login_required
def api_submit_answer(interview_id: int) -> Any:
    """Analyze and store a single question's verbal and non-verbal response."""
    user = get_current_user()
    assert user is not None
    interview = get_interview(interview_id, user_id=user["id"])
    if not interview:
        return jsonify({"error": "Interview not found."}), 404

    payload = request.get_json(silent=True) or {}
    questions = interview.get("summary", {}).get("questions", [])
    try:
        q_index = int(payload.get("question_index", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid question index."}), 400

    if q_index < 0 or q_index >= len(questions):
        return jsonify({"error": "Question index out of range."}), 400

    question_obj = questions[q_index]
    transcript = str(payload.get("transcript", ""))
    try:
        duration_seconds = float(payload.get("duration_seconds", 0.0))
    except (TypeError, ValueError):
        duration_seconds = 0.0

    mode = payload.get("mode", interview.get("mode", "Live"))
    if mode not in ("Live", "Demo"):
        mode = "Live"

    frame_results = payload.get("frame_results", [])
    if not isinstance(frame_results, list):
        frame_results = []

    verbal_result = analyze_verbal_answer(
        transcript=transcript,
        duration_seconds=duration_seconds,
        question_text=question_obj["question"],
        expected_keywords=question_obj.get("keywords", []),
    )
    nonverbal_metrics = aggregate_nonverbal_metrics(frame_results, mode=mode)

    save_answer(
        interview_id=interview_id,
        question_index=q_index,
        question_text=question_obj["question"],
        expected_keywords=question_obj.get("keywords", []),
        transcript=transcript,
        duration_seconds=duration_seconds,
        verbal_result=verbal_result,
        nonverbal_metrics=nonverbal_metrics,
    )

    return jsonify(
        {
            "saved": True,
            "question_index": q_index,
            "verbal": verbal_result,
            "nonverbal": nonverbal_metrics,
        }
    )


@app.route("/api/interview/<int:interview_id>/complete", methods=["POST"])
@login_required
def api_complete_interview(interview_id: int) -> Any:
    """Aggregate all question results, compute report summary, and finish interview."""
    user = get_current_user()
    assert user is not None
    interview = get_interview(interview_id, user_id=user["id"])
    if not interview:
        return jsonify({"error": "Interview not found."}), 404

    payload = request.get_json(silent=True) or {}
    mode = payload.get("mode", interview.get("mode", "Live"))
    if mode not in ("Live", "Demo"):
        mode = "Live"

    questions = interview.get("summary", {}).get("questions", [])
    answers = get_interview_answers(interview_id)

    if not answers:
        return jsonify({"error": "Please submit at least one answer before finishing."}), 400

    verbal_scores = [float(a["verbal_score"]) for a in answers]
    avg_verbal = round(sum(verbal_scores) / len(verbal_scores), 1)

    nv_available_answers = [
        a for a in answers if a["nonverbal_metrics"].get("available")
    ]
    has_nonverbal = len(nv_available_answers) > 0

    if has_nonverbal:
        avg_nonverbal = round(
            sum(float(a["nonverbal_metrics"].get("nonverbal_score", 0)) for a in nv_available_answers)
            / len(nv_available_answers),
            1,
        )
        overall_score = round(0.65 * avg_verbal + 0.35 * avg_nonverbal, 1)
    else:
        avg_nonverbal = 0.0
        overall_score = avg_verbal

    # Aggregate qualitative insights without duplicates
    strengths: list[str] = []
    improvements: list[str] = []
    suggestions: list[str] = []

    for ans in answers:
        fb = ans.get("feedback", {})
        for item in fb.get("strengths", []):
            if item not in strengths:
                strengths.append(item)
        for item in fb.get("improvements", []):
            if item not in improvements:
                improvements.append(item)
        for item in fb.get("suggestions", []):
            if item not in suggestions:
                suggestions.append(item)
        for item in ans["nonverbal_metrics"].get("suggestions", []):
            if item not in suggestions:
                suggestions.append(item)

    if not strengths:
        strengths.append("Completed the practice session and answered the interview prompts.")
    if not improvements:
        improvements.append("Continue practicing varied questions to maintain consistency under time limits.")
    if not suggestions:
        suggestions.append("Review your recorded answers and rehearse concise 45-90 second stories.")

    if has_nonverbal:
        face_vis_avg = round(
            sum(float(a["nonverbal_metrics"].get("face_visibility_pct", 0)) for a in nv_available_answers)
            / len(nv_available_answers),
            1,
        )
        facing_avg = round(
            sum(float(a["nonverbal_metrics"].get("facing_camera_pct", 0)) for a in nv_available_answers)
            / len(nv_available_answers),
            1,
        )
        latest_nv = nv_available_answers[-1]["nonverbal_metrics"]
        nonverbal_summary = {
            "available": True,
            "mode": latest_nv.get("mode", mode),
            "engine": latest_nv.get("engine", nv_analyzer.engine_name),
            "face_visibility_pct": face_vis_avg,
            "facing_camera_pct": facing_avg,
            "head_position": latest_nv.get("head_position", "Centered"),
            "posture_status": latest_nv.get("posture_status", "Level"),
            "disclaimer": NONVERBAL_DISCLAIMER,
        }
    else:
        nonverbal_summary = {
            "available": False,
            "mode": "Camera Off / Unavailable",
            "engine": "Not used in this session",
            "face_visibility_pct": 0.0,
            "facing_camera_pct": 0.0,
            "head_position": "Not measured",
            "posture_status": "Not measured",
            "disclaimer": NONVERBAL_DISCLAIMER,
        }

    summary = {
        "questions": questions,
        "practice_focus": interview.get("summary", {}).get("practice_focus", ""),
        "has_nonverbal": has_nonverbal,
        "nonverbal_summary": nonverbal_summary,
        "strengths": strengths[:5],
        "improvements": improvements[:5],
        "suggestions": suggestions[:6],
        "answered_count": len(answers),
        "total_questions": len(questions),
        "total_words": sum(int(a["word_count"]) for a in answers),
        "total_fillers": sum(int(a["filler_count"]) for a in answers),
        "avg_wpm": round(
            sum(float(a["wpm"]) for a in answers if float(a["wpm"]) > 0)
            / max(1, sum(1 for a in answers if float(a["wpm"]) > 0)),
            1,
        )
        if any(float(a["wpm"]) > 0 for a in answers)
        else 0.0,
        "avg_grammar": round(sum(float(a["grammar_score"]) for a in answers) / len(answers), 1),
        "avg_relevance": round(sum(float(a["relevance_score"]) for a in answers) / len(answers), 1),
    }

    complete_interview(
        interview_id=interview_id,
        mode=mode,
        verbal_score=avg_verbal,
        nonverbal_score=avg_nonverbal,
        overall_score=overall_score,
        summary=summary,
    )

    return jsonify(
        {
            "completed": True,
            "redirect_url": url_for("report_page", interview_id=interview_id),
        }
    )


@app.route("/report/<int:interview_id>")
@login_required
def report_page(interview_id: int) -> Any:
    """Module 6: Detailed feedback report for a completed interview."""
    user = get_current_user()
    assert user is not None
    interview = get_interview(interview_id, user_id=user["id"])
    if not interview:
        flash("Interview report not found.", "error")
        return redirect(url_for("dashboard"))

    if interview["status"] != "completed":
        return redirect(url_for("interview_page", interview_id=interview_id))

    answers = get_interview_answers(interview_id)
    return render_template("report.html", interview=interview, answers=answers)


@app.route("/api/health")
def health_check() -> Any:
    """Local health check endpoint."""
    return jsonify({"status": "ok", "nonverbal_engine": nv_analyzer.engine_name})


CHATBOT_FAQS = [
    {
        "question": "How do I start an interview?",
        "answer": "Sign in, open New Interview, choose a role and category, review the setup, then select Start Interview.",
        "keywords": ["start", "begin", "new interview", "practice", "setup"],
    },
    {
        "question": "How do I create or sign in to an account?",
        "answer": "Use Get Started to register with your name, email, and password. Use Sign In to return to an existing account.",
        "keywords": ["account", "login", "sign in", "register", "password", "email"],
    },
    {
        "question": "How does resume practice work?",
        "answer": "Open Resume Practice, upload your PDF or text resume, and generate role-focused interview questions.",
        "keywords": ["resume", "cv", "pdf", "resume practice", "upload"],
    },
    {
        "question": "Does the app record or store my camera?",
        "answer": "The camera is used for real-time non-verbal estimates only. Review the on-screen privacy notice; video is not shown as stored media.",
        "keywords": ["camera", "video", "privacy", "record", "mic", "microphone"],
    },
    {
        "question": "Where can I see interview feedback?",
        "answer": "After completing an interview, open the report to review scores, answers, and improvement feedback. Older sessions are available under Interview History.",
        "keywords": ["report", "feedback", "score", "history", "result", "answer"],
    },
    {
        "question": "What should I do if my camera or microphone is blocked?",
        "answer": "Allow camera and microphone permissions for this website in your browser, then reload the interview page.",
        "keywords": ["blocked", "permission", "camera", "microphone", "mic", "not working"],
    },
]


@app.route("/api/chatbot", methods=["POST"])
def chatbot_reply() -> Any:
    """Return a helpful FAQ response based on the visitor's question."""
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip().lower()
    if not message:
        return jsonify({
            "answer": "Ask me about starting an interview, accounts, resume practice, camera permissions, or reports.",
            "suggestions": [item["question"] for item in CHATBOT_FAQS[:4]],
        })

    best_match = None
    best_score = 0
    for item in CHATBOT_FAQS:
        searchable = f"{item['question']} {' '.join(item['keywords'])}".lower()
        score = sum(1 for keyword in item["keywords"] if keyword in message)
        if score > best_score and score > 0:
            best_score = score
            best_match = item

    if best_match:
        return jsonify({
            "answer": best_match["answer"],
            "suggestions": [
                item["question"]
                for item in CHATBOT_FAQS
                if item is not best_match
            ][:3],
        })

    return jsonify({
        "answer": "I can help with this platform's interview setup, account access, resume practice, camera permissions, and reports.",
        "suggestions": [item["question"] for item in CHATBOT_FAQS[:4]],
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
