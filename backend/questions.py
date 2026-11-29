"""Curated interview question bank and session generator."""

from __future__ import annotations

import random
from typing import Any

CATEGORIES = [
    "HR Interview",
    "Technical Interview",
    "General Interview",
]

ROLES = [
    "Software Engineer",
    "Frontend Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Data Analyst",
    "Data Scientist",
    "DevOps Engineer",
    "QA Engineer",
    "Product Manager",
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

ROLE_QUESTION_BANK: dict[str, list[dict[str, Any]]] = {}


def _add_role_questions(
    role: str,
    topics: list[tuple[str, str, list[str], str]],
) -> None:
    ROLE_QUESTION_BANK[role] = [
        {
            "id": f"role_{role.lower().replace(' ', '_')}_{index + 1}",
            "question": question,
            "tip": tip,
            "keywords": keywords,
            "sample_demo_answer": sample_answer,
        }
        for index, (question, tip, keywords, sample_answer) in enumerate(topics)
    ]


_add_role_questions(
    "Software Engineer",
    [
        ("How would you design, test, and deploy a software feature end to end?", "Explain requirements, implementation, testing, observability, and rollout.", ["requirements", "design", "testing", "deployment", "monitoring"], "I would clarify the requirements and acceptance criteria, choose a small implementation that fits the existing architecture, add unit and integration tests, and verify staging behavior. I would then deploy behind a feature flag or gradual rollout and monitor logs and errors."),
        ("Describe how you would debug a production issue that is hard to reproduce.", "Use logs, metrics, tracing, isolation, and a safe verification step.", ["logs", "metrics", "trace", "reproduce", "rollback", "monitor"], "I would first protect customer impact and inspect recent releases, logs, metrics, and traces. Then I would reduce the issue to the smallest reproducible case and compare it with working traffic before applying a rollback or a narrowly scoped fix."),
        ("How do you balance clean code with fast delivery?", "Show that tradeoffs are explicit and complexity is managed incrementally.", ["tradeoff", "maintainable", "scope", "testing", "refactor"], "I start by choosing the simplest maintainable design and make risks visible before delivery. I protect behavior with tests and keep a short follow-up plan for worthwhile refactoring instead of allowing avoidable design debt."),
        ("Explain how you would choose a data structure for a performance-sensitive feature.", "Discuss access patterns, memory, complexity, and measurement.", ["complexity", "memory", "lookup", "collection", "benchmark"], "I would identify the actual access patterns and constraints, then compare structures by lookup, insertion, and memory cost. I would prototype the likely bottlenecks and benchmark with representative data before finalizing the choice."),
        ("Tell me about a code review where you gave or received important technical feedback.", "Focus on evidence, respectful communication, and the resulting improvement.", ["review", "feedback", "quality", "collaboration", "change"], "In one review, I noticed that a new helper combined validation and persistence and would be difficult to test. I suggested separating the concerns and proposed a concrete example. The team agreed, and the follow-up tests became clearer and faster to run."),
    ],
)

_add_role_questions(
    "Frontend Developer",
    [
        ("How do you make a complex web page accessible and responsive?", "Cover semantic HTML, keyboard use, testing, and layout.", ["semantic", "keyboard", "aria", "responsive", "screen reader"], "I start with semantic HTML and a logical DOM order, then add only the ARIA that is necessary. I test keyboard navigation and screen-reader behavior, and I use responsive layouts that do not depend on a single viewport size."),
        ("How would you improve the performance of a slow React or JavaScript interface?", "Measure first, then address rendering, payload, and network work.", ["profile", "render", "bundle", "network", "cache"], "I would collect browser traces and Core Web Vitals before changing code. Based on the evidence, I might remove unnecessary renders, split the bundle, defer non-critical assets, or improve API payloads."),
        ("Describe how you handle state management in a frontend application.", "Separate server state, local state, and global state with clear ownership.", ["state", "cache", "global", "component", "server"], "I keep data close to the component that owns it and distinguish server cache from interaction state. For cross-page state, I use the smallest shared store that provides predictable updates."),
        ("How do you test frontend components?", "Discuss behavior tests, accessibility checks, and integration boundaries.", ["unit", "integration", "accessibility", "browser", "mock"], "I test component behavior and user interactions rather than implementation details, with integration tests around API boundaries. I also include keyboard and accessibility checks in automated or browser-driven tests."),
        ("How would you build a reusable design-system component?", "Address API design, edge cases, accessibility, and documentation.", ["props", "variants", "a11y", "tokens", "documentation"], "I would define a small, predictable component API and use design tokens for visual consistency. I would document variants, keyboard behavior, and edge cases, then test the component in representative layouts."),
    ],
)

_add_role_questions(
    "Backend Developer",
    [
        ("How would you design a reliable REST or HTTP API?", "Mention resources, status codes, validation, idempotency, and versioning.", ["endpoint", "validation", "status", "idempotency", "version"], "I would define stable resource-oriented endpoints and consistent validation and error responses. I would make mutating operations idempotent where possible and document pagination, authentication, and versioning behavior."),
        ("How do you prevent and diagnose database performance problems?", "Discuss indexes, query plans, transactions, and connection pooling.", ["index", "query", "execution plan", "transaction", "connection"], "I start by measuring slow queries and reviewing execution plans. Then I add appropriate indexes, reduce unnecessary reads or N+1 queries, and verify transaction and connection-pool behavior."),
        ("How would you secure a backend service?", "Cover authentication, authorization, input validation, secrets, and auditing.", ["authentication", "authorization", "validation", "secrets", "audit"], "I would authenticate requests, enforce authorization at every protected operation, validate inputs, and keep secrets outside source control. I would also add audit logs and rate limiting for sensitive endpoints."),
        ("Explain an approach for processing a background job safely.", "Include retries, deduplication, failure handling, and observability.", ["queue", "retry", "idempotency", "dead letter", "logging"], "I would use a durable queue and make the worker operation idempotent. Retries should use limits and backoff, permanent failures should be visible, and job metrics and logs should connect to a traceable record."),
        ("How do you choose between synchronous and asynchronous communication?", "Compare latency, coupling, reliability, and operational complexity.", ["latency", "coupling", "queue", "retry", "consistency"], "I prefer a synchronous request for an immediate and strongly consistent result. When work can be delayed or retried, an asynchronous queue can reduce coupling and absorb traffic spikes, but it adds delivery and ordering concerns."),
    ],
)

_add_role_questions(
    "Full Stack Developer",
    [
        ("How would you build a full-stack feature from the UI to the database?", "Trace requirements across API, state, storage, tests, and deployment.", ["ui", "api", "database", "tests", "deployment"], "I would begin by defining the user flow and API contract, then implement the UI and backend with end-to-end tests. I would prepare migrations, environment configuration, and monitoring before deploying the feature."),
        ("How do you decide what belongs in the frontend and what belongs in the backend?", "Use security, source of truth, validation, and user responsiveness.", ["validation", "security", "source of truth", "latency", "ownership"], "The server owns authorization and the authoritative rules, while the frontend owns immediate interaction and accessible presentation. I duplicate essential validation for a better experience but never rely on frontend validation alone."),
        ("Describe how you troubleshoot a request that fails across several layers.", "Correlate browser, network, API, database, and logs.", ["browser", "network", "api", "database", "trace"], "I would start with a reproducible request and trace its request ID through browser network data and server logs. Then I would isolate whether the failure is in validation, authentication, application logic, or storage."),
        ("How do you protect a full-stack app from common security risks?", "Cover OWASP basics, escaping, CORS, authentication, and dependencies.", ["xss", "csrf", "cors", "authentication", "dependency"], "I would use framework escaping, secure authentication and authorization, strict CORS and CSRF protections where appropriate, and output-safe validation. I would also keep dependencies updated and run security-focused tests."),
        ("How do you divide work and communicate across a full-stack team?", "Show clear interfaces, ownership, progress updates, and integration practices.", ["contract", "ownership", "integration", "communication", "review"], "I agree on API contracts and acceptance criteria early, make ownership explicit, and integrate often. I provide concise progress updates and surface interface risks before they become last-minute blockers."),
    ],
)

_add_role_questions(
    "Data Analyst",
    [
        ("How would you investigate a sudden drop in a key business metric?", "Use segmentation, trends, data quality checks, and a clear hypothesis.", ["trend", "segment", "hypothesis", "data quality", "metric"], "I would confirm the data pipeline and metric definition, inspect the trend over the same population, and segment by the dimensions most likely to explain the change. I would test the leading hypothesis before presenting a conclusion."),
        ("Explain the difference between correlation and causation in a business analysis.", "Use evidence, confounding variables, and experiment design.", ["correlation", "causation", "confounder", "experiment", "bias"], "Correlation describes a relationship, but it does not prove that one variable caused another. I would look for confounders and, when feasible, use a controlled experiment or a clearly stated causal framework."),
        ("How do you ensure that a dashboard is accurate and useful?", "Discuss definitions, data lineage, validation, and user needs.", ["definition", "lineage", "validation", "kpi", "stakeholder"], "I align KPI definitions and grain with stakeholders, validate totals against source systems, and document lineage. I also test filters and edge cases and keep the dashboard focused on decisions."),
        ("What SQL concepts do you use to answer complex business questions?", "Mention joins, windows, CTEs, aggregation, and query validation.", ["join", "window", "cte", "aggregate", "filter"], "I use joins and CTEs to express the grain clearly, window functions for rankings or trends, and aggregation for summary metrics. I validate totals and inspect edge records before trusting the result."),
        ("How do you communicate findings to a nontechnical stakeholder?", "Lead with insight, evidence, limitations, and action.", ["insight", "story", "evidence", "limitation", "action"], "I lead with the decision or change the analysis implies, then show only the evidence needed to support it. I state limitations and uncertainty and recommend a specific next action."),
    ],
)

_add_role_questions(
    "Data Scientist",
    [
        ("How would you frame a machine-learning problem from a business objective?", "Clarify outcome, baseline, label quality, metric, and constraints.", ["objective", "baseline", "label", "metric", "leakage"], "I would translate the objective into a prediction or decision problem and identify the correct label and evaluation window. I would establish a simple baseline and check data leakage and operational constraints."),
        ("How do you choose and report an evaluation metric?", "Link metric choice to class balance and business cost.", ["precision", "recall", "auc", "cost", "baseline"], "I choose a metric that reflects the business cost of each error and examine class balance. I report confidence intervals and a baseline, not only an aggregate score."),
        ("What steps help prevent data leakage?", "Mention temporal splits, fitted transformations, and pipeline isolation.", ["split", "pipeline", "temporal", "transform", "validation"], "I make the validation split before fitting transformations and use a temporal split when the data is time-dependent. I keep preprocessing inside the same pipeline for every training and test fold."),
        ("How would you monitor a model after deployment?", "Discuss drift, quality, bias, incident triggers, and retraining.", ["drift", "performance", "fairness", "alert", "retrain"], "I would monitor input drift, prediction distribution, downstream outcomes, and performance where labels are available. Clear alerts and ownership should trigger investigation or retraining rather than an automatic release."),
        ("How do you explain a model result to a product team?", "Use plain language, uncertainty, examples, and limitations.", ["feature", "explanation", "uncertainty", "limitation", "impact"], "I explain the model's input, output, and likely failure cases in terms of the product decision. I include uncertainty and examples of errors instead of overstating a causal or exact interpretation."),
    ],
)

_add_role_questions(
    "DevOps Engineer",
    [
        ("How would you design a CI/CD pipeline for a production service?", "Cover build, tests, artifacts, environments, approval, and rollback.", ["build", "test", "artifact", "deployment", "rollback"], "I would build an immutable artifact once and run fast validation before promotion to staging and production. Deployments would be repeatable and observable, with approvals and automated rollback criteria."),
        ("How do you handle secrets and configuration securely?", "Discuss secret managers, least privilege, rotation, and environment separation.", ["vault", "least privilege", "rotation", "environment", "audit"], "I keep secrets in a dedicated secret manager and grant only the permissions required by the service. I rotate credentials regularly and keep environment-specific configuration outside source control."),
        ("Describe how you would improve infrastructure reliability.", "Use SLIs, SLOs, redundancy, load tests, and incident review.", ["sli", "slo", "redundancy", "capacity", "incident"], "I would define user-facing SLIs and SLOs, identify single points of failure, and test capacity and failure recovery. Incident reviews would produce owners and concrete preventative actions."),
        ("How do you troubleshoot a container or Kubernetes deployment?", "Correlate manifests, events, logs, resources, probes, and networking.", ["pod", "logs", "event", "probe", "network", "resource"], "I would inspect rollout status and events, container logs, probe and resource settings, and network connectivity. I would change one likely cause at a time and verify the pod reaches readiness."),
        ("How do you reduce cloud cost without harming reliability?", "Discuss rightsizing, scheduling, storage lifecycle, and measurement.", ["cost", "rightsize", "schedule", "storage", "budget"], "I would tag resources, set budgets, and measure unit cost per workload. Then I would remove idle resources, rightsize with utilization data, schedule non-production workloads, and protect capacity reserves."),
    ],
)

_add_role_questions(
    "QA Engineer",
    [
        ("How do you decide what to automate in a test suite?", "Consider risk, repetition, stability, feedback speed, and maintenance.", ["risk", "automation", "regression", "stable", "maintenance"], "I prioritize critical flows that are repeated, automatable, and stable. I keep a smaller set of fast unit and API checks and reserve broad browser automation for high-value scenarios."),
        ("Describe how you report a software defect.", "Include reproduction, environment, evidence, severity, and expected behavior.", ["reproduce", "environment", "severity", "evidence", "expected"], "I include clear prerequisites and reproduction steps, the actual and expected behavior, environment details, severity, and evidence such as logs or screenshots. I keep the report focused so developers can reproduce it quickly."),
        ("How would you test an API that has many edge cases?", "Discuss contract, boundaries, data setup, status codes, and negative tests.", ["contract", "boundary", "auth", "status", "negative"], "I would establish the API contract and test valid and invalid boundaries, authentication, authorization, and required status codes. I would automate reusable setup and include malformed and missing data cases."),
        ("How do you balance speed with test coverage?", "Use risk-based prioritization and layered test feedback.", ["risk", "coverage", "layer", "smoke", "release"], "I map release risk and place the fastest checks at lower layers. Smoke tests protect immediate delivery, while targeted integration and exploratory tests cover changing or high-risk areas."),
        ("How do you participate in an agile quality process?", "Mention refinement, acceptance criteria, shift-left testing, and retrospectives.", ["refinement", "acceptance", "shift left", "exploratory", "retrospective"], "I join refinement to clarify acceptance criteria and identify risks early. I add test ideas to the workflow and use exploratory sessions and retrospectives to improve coverage for future work."),
    ],
)

_add_role_questions(
    "Product Manager",
    [
        ("How do you decide which feature to build next?", "Use user impact, evidence, strategic fit, effort, and tradeoffs.", ["impact", "evidence", "priority", "effort", "strategy"], "I compare opportunities using user impact, evidence, strategic fit, effort, and risk. I make assumptions explicit and choose the smallest experiment that can validate a priority."),
        ("How would you handle conflicting feedback from stakeholders?", "Clarify goals, users, evidence, authority, and a shared decision process.", ["stakeholder", "user", "evidence", "tradeoff", "alignment"], "I separate the underlying goals and identify who represents the affected user. I compare evidence and constraints, explain the tradeoff, and reach a documented decision with an owner."),
        ("Describe how you write a useful product requirement.", "Include problem, outcome, users, scope, constraints, and metrics.", ["problem", "outcome", "scope", "acceptance", "metric"], "I start with the user problem and desired outcome, then define the target users, scope, constraints, and success metric. Acceptance criteria give engineering and QA a clear shared definition."),
        ("How do you measure whether a launched feature succeeded?", "Define leading and lagging metrics before launch and inspect segments.", ["metric", "baseline", "adoption", "outcome", "segment"], "I define a baseline and one leading and one lagging outcome metric before launch. I inspect adoption and negative signals across relevant segments rather than relying only on a launch date."),
        ("Tell me how you would respond when a launch underperforms.", "Diagnose product, delivery, adoption, measurement, and next experiment.", ["underperform", "diagnose", "adoption", "experiment", "iterate"], "I would verify the measurement, separate delivery issues from user response, and examine the funnel and feedback. Then I would prioritize a focused experiment or a decision to change or stop the feature."),
    ],
)


def generate_questions(category: str, count: int = 3, role: str | None = None) -> list[dict[str, Any]]:
    """Return role-specific questions, or category questions for older interview flows."""
    if role in ROLE_QUESTION_BANK:
        pool = list(ROLE_QUESTION_BANK[role])
    else:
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
