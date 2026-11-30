# AI-Powered Mock Interview Platform for Personalized Verbal and Non-Verbal Feedback

A local web application built with **Python Flask**, **SQLite**, **HTML/CSS/JavaScript**, **Web Speech API**, **OpenCV**, **MediaPipe**, and **Chart.js** to help students practice job interviews and review structured verbal and non-verbal feedback.

---

## Features & Modules

1. **User Authentication & Profile (`backend/auth.py`, `database.py`)**
   - Student registration and login with salted password hashing (`werkzeug.security`) stored in PostgreSQL when `DATABASE_URL` is configured, or SQLite for local development. Login can optionally keep the signed-in session active for 30 days without storing the password.
2. **Interview Setup (`backend/questions.py`)**
   - Choose **HR Interview**, **Technical Interview**, or **General Interview**, configure 3–5 questions, and select Live or Demo mode. When `GEMINI_API_KEY` is configured, Gemini generates role-focused questions; the curated local question bank remains the fallback.
3. **Mock Interview Room (`templates/interview.html`, `static/js/interview.js`)**
   - Displays one question at a time with guidance tips and an answer timer.
   - Automatically reads each question aloud using browser speech; the interview room button can replay it.
   - Requests camera permission when a Live interview begins and microphone permission when the user starts answering. Demo Mode does not request camera access.
   - Gracefully falls back to editable typed answers or **Demo Mode** if camera, microphone, or Web Speech API is unavailable.
4. **Verbal Feedback (`backend/verbal_analyzer.py`)**
   - Analyzes speaking speed (WPM), filler words (`um`, `uh`, `like`, `you know`, etc.), answer length, basic grammar/clarity heuristics, and keyword relevance.
   - Requires **no paid APIs**.
5. **Non-Verbal Feedback (`backend/nonverbal_analyzer.py`)**
   - Uses **MediaPipe** and **OpenCV** (with automatic OpenCV Haar Cascade fallback when MediaPipe solutions are unavailable) to evaluate **face visibility**, **head position**, **basic posture**, and **camera orientation**.
   - Shows a reminder below the camera metrics after the face is not detected in consecutive frames. It clears as soon as the face detector sees a face again; turning or sitting off-center does not trigger a visibility warning. The interview continues.
   - Explicitly measures visible camera framing indicators only — it does **not** claim to detect emotions or internal confidence.
6. **Feedback Reports & Interview History (`templates/report.html`, `templates/interview_history.html`, `templates/dashboard.html`, `static/js/charts.js`)**
   - Displays overall, verbal, and non-verbal scores, strengths, areas for improvement, personalized suggestions, per-question breakdowns, and Chart.js progress graphs.
   - Dashboard includes average, best, and latest overall scores, completed interview history, and an adaptive practice recommendation with skill trends. The Interview History page lists all sessions and links to each completed feedback report.
7. **Resume-based Practice (`templates/resume_setup.html`, `backend/resume_interviewer.py`)**
   - Choose a target role and upload a PDF, DOCX, or TXT resume to generate role-framed questions using experience and project details extracted from it, with optional browser voice playback. The original resume file is not saved. Resume text is only sent to Google Gemini if the user explicitly selects the opt-in checkbox.

## Architecture & Data

- `app.py` provides Flask page routes, authenticated JSON endpoints, and report aggregation.
- `backend/` contains authentication, categorized and resume-based question generation, and local verbal/non-verbal analysis.
- `database.py` creates the `users`, `interviews`, and `interview_answers` tables on startup. It uses PostgreSQL when `DATABASE_URL` is set and SQLite otherwise. Passwords are stored as salted hashes.
- `templates/` contains the shared layout and landing, authentication, setup, resume practice, interview, dashboard, and report pages. `static/` contains responsive CSS, browser interaction code, and the local Chart.js library.
- Webcam frames are analyzed in memory and are not saved as image files. `uploads/` is created for optional future uploads; `models/` holds the local MediaPipe models.
- The health endpoint is `GET /api/health`.

---

## Folder Structure

```text
mock-interview-platform/
├── app.py
├── database.py
├── requirements.txt
├── README.md
├── backend/
│   ├── __init__.py
│   ├── auth.py
│   ├── questions.py
│   ├── verbal_analyzer.py
│   └── nonverbal_analyzer.py
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── auth.html
│   ├── dashboard.html
│   ├── setup.html
│   ├── interview.html
│   └── report.html
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── main.js
│       ├── interview.js
│       ├── charts.js
│       └── chart.umd.min.js
├── uploads/
└── models/
```

---

## Installation & Running in VS Code

Open the `mock-interview-platform` folder in **VS Code**, then open the VS Code Integrated Terminal (`Ctrl + ~`) and run:

### Windows (PowerShell)
```powershell
cd mock-interview-platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

### macOS / Linux
```bash
cd mock-interview-platform
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in **Google Chrome** or **Microsoft Edge** (recommended for Web Speech API support).

> **Note:** On browsers without Web Speech API (e.g., Firefox) or devices without a webcam/microphone, you can still type answers directly or use **Demo Mode** / **Fill Demo Answer** to experience the complete evaluation and reporting pipeline.

Successful sign-in and registration keep the browser signed in for up to 30 days using Flask's signed session cookie; the password is not stored in the cookie. Keep `FLASK_SECRET_KEY` stable across restarts or existing sessions will no longer validate. Do not commit the key to the repository. You can generate one with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

## Deploying on Render

GitHub stores this project's source code; it does not run the Flask server. To publish the website:

1. Sign in to Render and choose **New → Blueprint**.
2. Connect `bindelamokshithreddy/mock-interview-platform`.
3. Review the `render.yaml` configuration and create the service.
4. Wait for the build and deploy to finish, then open the HTTPS URL Render provides.

The Render Blueprint keeps the web service on its free plan and supports a hosted PostgreSQL database through the `DATABASE_URL` environment variable. Create a database with a provider that offers a free tier (for example, Neon or Supabase), then add its connection URL to the Render service's environment settings. Do not commit the URL to GitHub or send it in chat. Free database tiers have provider-specific limits and may change. If `DATABASE_URL` is absent, the app falls back to local SQLite, which Render can erase during a restart or deploy.

## Troubleshooting

- **Forgotten login after a restart:** Check that `FLASK_SECRET_KEY` is configured and unchanged and that `DATABASE_URL` points to your hosted PostgreSQL database. Passwords are stored as salted hashes, not recoverable plaintext.
- **Account or interview history disappeared on Render:** Confirm `DATABASE_URL` is set and the database provider is active. The app's SQLite fallback is temporary on Render.
- **Microphone or webcam unavailable:** Allow the relevant browser permission and use HTTPS (or localhost). If speech recognition is unavailable, type the answer; use Demo Mode to exercise the sample-answer and report flow without hardware.
- **Camera enabled but no preview:** Allow camera access when a Live interview begins, close other apps using the camera, and switch between Demo and Live Mode to retry. The interview room waits for a video frame before showing the camera as active and reports playback failures.
- **No camera feedback:** Live Mode requests camera access when the interview begins; use Demo Mode to practice without a webcam. The app reports visible framing/posture indicators only and does not infer precise eye gaze, emotion, or confidence.
- **Dashboard chart is missing:** Confirm the local Chart.js asset loads. Numeric scores and interview history remain available if the chart cannot render.

### Enabling Gemini question generation

1. Create a Gemini API key in Google AI Studio.
2. Add `GEMINI_API_KEY` as a secret environment variable in the Render service (or in the local `.env` file). Never commit or share the key.
3. Optionally set `GEMINI_MODEL`; the default is `gemini-3.8-flash`.
4. Restart or redeploy the service. If Gemini is unavailable, the app logs the failure and uses its local question generator.

Resume text is not sent to Gemini unless the user opts in on the resume practice form.
