"""Curated interview question bank and session generator."""

from __future__ import annotations

import random
from typing import Any

CATEGORIES = [
    "HR Interview",
    "Technical Interview",
    "General Interview",
]

QUESTION_BANK: dict[str, list[dict[str, Any]]] = {
    "HR Interview": [
        {
            "id": "hr_1",
            "question": "Tell me about yourself and what motivates you in your career.",
            "tip": "Structure your answer as Present -> Past -> Future (education, key project, career goal).",
            "keywords": ["background", "education", "project", "skills", "experience", "goal", "learn", "team"],
            "sample_demo_answer": (
                "I am a final-year computer science student with hands-on experience building web applications "
                "using Python and JavaScript. During my academic project, I collaborated with a team of three to "
                "design a student task portal, where I improved page load times and database queries. I enjoy solving "
                "practical problems and I am eager to join an engineering team where I can contribute and continue learning."
            ),
        },
        {
            "id": "hr_2",
            "question": "Describe a challenge you faced in a team project and how you resolved it.",
            "tip": "Use the STAR method: Situation, Task, Action, and measurable Result.",
            "keywords": ["team", "challenge", "problem", "communication", "action", "solution", "resolved", "result"],
            "sample_demo_answer": (
                "In our semester project, two teammates had conflicting approaches for the API format, which slowed "
                "integration. I suggested a short review meeting where we listed the requirements and agreed on a shared "
                "JSON schema. After documenting the endpoints clearly, we finished integration two days ahead of schedule."
            ),
        },
        {
            "id": "hr_3",
            "question": "What is one of your biggest strengths and one area you are actively improving?",
            "tip": "Support your strength with a concrete example and show real steps you take to improve.",
            "keywords": ["strength", "example", "improve", "practice", "feedback", "organized", "learn", "progress"],
            "sample_demo_answer": (
                "One of my key strengths is breaking large tasks into manageable milestones, which helped my team deliver "
                "our capstone project on time. An area I am actively improving is public speaking under time pressure. "
                "To build consistency, I practice explaining technical topics clearly in weekly study groups."
            ),
        },
        {
            "id": "hr_4",
            "question": "Why are you interested in this role, and what do you hope to learn in your first six months?",
            "tip": "Connect your existing skills to the role and mention specific learning goals.",
            "keywords": ["role", "interest", "skills", "contribute", "learn", "growth", "company", "impact"],
            "sample_demo_answer": (
                "I am excited about this role because it combines backend problem solving with user-facing features. "
                "In my first six months, I want to learn your code review workflow, strengthen my testing habits, "
                "and contribute reliable features alongside experienced mentors."
            ),
        },
        {
            "id": "hr_5",
            "question": "How do you handle tight deadlines or multiple competing priorities?",
            "tip": "Explain how you prioritize, communicate early, and maintain quality.",
            "keywords": ["deadline", "prioritize", "schedule", "communicate", "plan", "focus", "quality", "task"],
            "sample_demo_answer": (
                "When managing tight deadlines, I first list all deliverables by urgency and impact. I break each task "
                "into focused blocks, complete high-risk items early, and update my team proactively if scope changes. "
                "This helped me submit both my final project report and lab exams without rushing quality."
            ),
        },
        {
            "id": "hr_6",
            "question": "Tell me about a time you received constructive criticism and what you did next.",
            "tip": "Show openness to feedback and explain the positive change you made.",
            "keywords": ["feedback", "criticism", "listen", "improve", "change", "review", "better", "learned"],
            "sample_demo_answer": (
                "During a code review, my mentor pointed out that my functions were too long and hard to test. "
                "Instead of feeling discouraged, I asked for an example, refactored the module into smaller functions, "
                "and added unit tests. Since then, keeping functions focused has become part of my normal workflow."
            ),
        },
    ],
    "Technical Interview": [
        {
            "id": "tech_1",
            "question": "Explain the difference between a list (array) and a dictionary (hash map), and when you would use each.",
            "tip": "Compare ordering, lookup complexity, and practical use cases.",
            "keywords": ["index", "key", "value", "lookup", "order", "complexity", "hash", "search"],
            "sample_demo_answer": (
                "A list stores ordered items accessed by numeric index, which works well when order matters or when iterating "
                "sequentially. A dictionary stores key-value pairs using hashing, giving average constant-time lookup by key. "
                "I use a list for ordered collections and a dictionary when fast lookup by ID or name is required."
            ),
        },
        {
            "id": "tech_2",
            "question": "What is a REST API, and how do GET and POST requests differ?",
            "tip": "Cover HTTP methods, purpose, safety/idempotency, and request body vs query parameters.",
            "keywords": ["http", "get", "post", "endpoint", "json", "server", "client", "data", "body"],
            "sample_demo_answer": (
                "A REST API lets a client and server exchange resources over HTTP using standard endpoints and status codes. "
                "A GET request retrieves data without changing server state and sends parameters in the URL. A POST request "
                "submits data in the request body, typically to create a new record or trigger an action on the server."
            ),
        },
        {
            "id": "tech_3",
            "question": "Explain how primary keys and foreign keys work in a relational database like SQLite.",
            "tip": "Mention uniqueness, relationships between tables, and data integrity.",
            "keywords": ["table", "unique", "primary", "foreign", "relationship", "join", "integrity", "row"],
            "sample_demo_answer": (
                "A primary key uniquely identifies every row in a table, ensuring no duplicate records exist. "
                "A foreign key in another table references that primary key to link related records, such as connecting "
                "interviews to a user ID. Together, they preserve referential integrity across tables."
            ),
        },
        {
            "id": "tech_4",
            "question": "Describe a technical bug you debugged recently and the steps you took to fix it.",
            "tip": "Highlight how you reproduced the issue, inspected logs/state, and verified the fix.",
            "keywords": ["bug", "reproduce", "debug", "logs", "error", "cause", "fix", "test"],
            "sample_demo_answer": (
                "While building a Flask app, form submissions failed intermittently with a database lock error. "
                "I reproduced the issue locally, inspected the connection logs, and noticed one helper left a connection open. "
                "Wrapping queries in a context manager resolved the lock, and I verified it by running repeated API tests."
            ),
        },
        {
            "id": "tech_5",
            "question": "What are the main principles of Object-Oriented Programming, and why are they useful?",
            "tip": "Briefly define encapsulation, inheritance, polymorphism, and abstraction with clarity.",
            "keywords": ["encapsulation", "inheritance", "polymorphism", "abstraction", "class", "object", "reusable", "maintain"],
            "sample_demo_answer": (
                "Object-Oriented Programming organizes code around classes and objects using encapsulation, inheritance, "
                "polymorphism, and abstraction. Encapsulation protects internal data, abstraction hides complexity behind clean "
                "interfaces, and inheritance with polymorphism helps reuse and extend behavior cleanly as projects grow."
            ),
        },
        {
            "id": "tech_6",
            "question": "How would you improve the performance of a slow web page or backend endpoint?",
            "tip": "Discuss profiling first, database queries/indexing, payload size, and caching.",
            "keywords": ["measure", "profile", "query", "index", "cache", "payload", "latency", "optimize"],
            "sample_demo_answer": (
                "First I would measure where the bottleneck occurs using browser DevTools and server timing logs. "
                "On the backend, I would optimize slow SQL queries, add indexes on filtered columns, and cache repeated reads. "
                "On the frontend, I would reduce payload sizes and avoid blocking scripts before rendering."
            ),
        },
    ],
    "General Interview": [
        {
            "id": "gen_1",
            "question": "Walk me through a project you are proud of and your exact contribution to it.",
            "tip": "Explain the problem solved, tools used, your ownership, and the outcome.",
            "keywords": ["project", "built", "problem", "technology", "contribution", "feature", "result", "learned"],
            "sample_demo_answer": (
                "I built a mock interview practice platform using Flask, SQLite, and JavaScript to help students rehearse "
                "answers before placements. My main contribution was designing the verbal scoring pipeline and connecting "
                "the frontend speech transcription to the database report view, making practice measurable."
            ),
        },
        {
            "id": "gen_2",
            "question": "Where do you see yourself growing professionally over the next two to three years?",
            "tip": "Align realistic skill growth with meaningful team contribution.",
            "keywords": ["growth", "skills", "responsibility", "learn", "project", "mentor", "career", "goal"],
            "sample_demo_answer": (
                "Over the next two to three years, I aim to become a dependable software engineer who designs clean, "
                "well-tested features independently. I want to deepen my system design skills, collaborate closely with "
                "product teams, and eventually mentor incoming interns."
            ),
        },
        {
            "id": "gen_3",
            "question": "How do you keep your technical and communication skills up to date?",
            "tip": "Mention consistent habits such as building small projects, reading docs, or peer practice.",
            "keywords": ["practice", "read", "documentation", "projects", "learn", "feedback", "habit", "improve"],
            "sample_demo_answer": (
                "I stay current by building small focused projects when learning a new tool and reading official documentation "
                "rather than relying only on summaries. For communication, I rehearse explaining technical choices out loud "
                "and ask peers for honest feedback on clarity."
            ),
        },
        {
            "id": "gen_4",
            "question": "What kind of work environment helps you perform at your best?",
            "tip": "Focus on collaboration, clear expectations, and constructive feedback.",
            "keywords": ["collaboration", "communication", "feedback", "clear", "team", "supportive", "goals", "focus"],
            "sample_demo_answer": (
                "I do my best work in a collaborative environment with clear goals and open communication. "
                "Having regular check-ins and constructive feedback lets me stay aligned with the team while still having "
                "focused time to solve problems independently."
            ),
        },
        {
            "id": "gen_5",
            "question": "If you were asked to learn an unfamiliar tool within a week for a project, how would you approach it?",
            "tip": "Describe a structured learning plan: docs, small prototype, testing, and asking targeted questions.",
            "keywords": ["documentation", "prototype", "small", "test", "plan", "steps", "ask", "apply"],
            "sample_demo_answer": (
                "I would start by reading the official quickstart guide to understand core concepts, then build a minimal "
                "working prototype on day two. Once I hit edge cases, I would write small tests and ask specific questions "
                "from teammates so I can apply the tool reliably by the end of the week."
            ),
        },
        {
            "id": "gen_6",
            "question": "What motivates you to do thorough work even on routine tasks?",
            "tip": "Connect attention to detail with user impact and team reliability.",
            "keywords": ["quality", "reliable", "users", "team", "detail", "trust", "standards", "consistent"],
            "sample_demo_answer": (
                "Even routine tasks affect the reliability of the whole product and the people depending on it. "
                "Maintaining consistent standards in validation, naming, and testing saves teammates debugging time later "
                "and builds trust across the project."
            ),
        },
    ],
}


def generate_questions(category: str, count: int = 3) -> list[dict[str, Any]]:
    """Return a randomized non-repeating set of questions for the selected category."""
    normalized = category if category in QUESTION_BANK else "General Interview"
    pool = list(QUESTION_BANK[normalized])
    safe_count = max(1, min(int(count), len(pool)))
    chosen = random.sample(pool, safe_count)
    return [
        {
            "question_index": idx,
            "id": item["id"],
            "question": item["question"],
            "tip": item["tip"],
            "keywords": item["keywords"],
            "sample_demo_answer": item["sample_demo_answer"],
        }
        for idx, item in enumerate(chosen)
    ]
