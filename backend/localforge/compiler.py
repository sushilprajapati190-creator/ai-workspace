"""Prompt Compiler + Requirement Engine.

Transforms a loose natural-language request into a structured requirement
specification with sensible inferred defaults, then decomposes it into an
ordered task graph. Fully deterministic - no LLM required.
"""
import re

APP_PROFILES = {
    "crm": {
        "label": "Customer Relationship Management (CRM)",
        "features": ["Authentication & roles", "Dashboard with KPIs", "Leads list",
                     "Lead details", "Contacts", "Search & filters", "Analytics",
                     "Activity timeline", "Responsive UI"],
        "entities": ["User", "Lead", "Contact", "Activity", "Note"],
    },
    "ecommerce": {
        "label": "E-commerce platform",
        "features": ["Authentication", "Product catalog", "Product details", "Cart",
                     "Checkout", "Orders", "Payments", "Admin dashboard", "Search & filters"],
        "entities": ["User", "Product", "Category", "Cart", "Order", "Payment"],
    },
    "clinic": {
        "label": "Clinic / medical management",
        "features": ["Authentication & roles", "Patients", "Appointments", "Doctors",
                     "Prescriptions", "Billing", "Calendar", "Dashboard"],
        "entities": ["User", "Patient", "Doctor", "Appointment", "Prescription", "Invoice"],
    },
    "blog": {
        "label": "Blog / content platform",
        "features": ["Authentication", "Posts CRUD", "Rich editor", "Categories & tags",
                     "Comments", "Search"],
        "entities": ["User", "Post", "Category", "Tag", "Comment"],
    },
    "chat": {
        "label": "Chat / messaging application",
        "features": ["Authentication", "Real-time messaging", "Conversations",
                     "Presence", "Typing indicators", "Notifications"],
        "entities": ["User", "Conversation", "Message"],
    },
    "dashboard": {
        "label": "Analytics dashboard",
        "features": ["Authentication", "KPI cards", "Charts", "Data tables",
                     "Filters", "Export", "Responsive layout"],
        "entities": ["User", "Metric", "Report"],
    },
    "api": {
        "label": "Backend API service",
        "features": ["REST endpoints", "Validation", "Authentication", "CRUD",
                     "Error handling", "OpenAPI docs", "Tests"],
        "entities": ["Resource", "User"],
    },
    "generic": {
        "label": "Web application",
        "features": ["Authentication", "Core CRUD", "Dashboard", "Responsive UI"],
        "entities": ["User", "Item"],
    },
}

PROFILE_KEYWORDS = {
    "crm": ["crm", "lead", "sales pipeline", "customer relation"],
    "ecommerce": ["e-commerce", "ecommerce", "shop", "store", "cart", "checkout", "product catalog"],
    "clinic": ["clinic", "medical", "patient", "hospital", "healthcare", "appointment"],
    "blog": ["blog", "cms", "article", "post"],
    "chat": ["chat", "messaging", "messenger", "conversation"],
    "dashboard": ["dashboard", "analytics", "kpi", "metrics report"],
    "api": ["api", "backend service", "microservice", "rest service"],
}


def detect_profile(text):
    t = text.lower()
    best, score = "generic", 0
    for key, kws in PROFILE_KEYWORDS.items():
        s = sum(1 for k in kws if k in t)
        if s > score:
            best, score = key, s
    return best


def _wants(text, kw):
    return any(k in text.lower() for k in kw)


def compile_prompt(request):
    text = request or ""
    profile_key = detect_profile(text)
    profile = APP_PROFILES[profile_key]

    features = list(profile["features"])
    # Merge explicitly requested features.
    for extra, kws in {
        "Authentication & authorization": ["auth", "login", "sign in", "signup"],
        "Payments": ["payment", "stripe", "billing", "subscription"],
        "File upload": ["upload", "file", "image", "attachment"],
        "Notifications": ["notification", "email alert", "reminder"],
        "Real-time updates": ["real-time", "realtime", "websocket", "live"],
        "Search & filters": ["search", "filter"],
        "Analytics & reporting": ["analytics", "report", "chart"],
        "Admin panel": ["admin"],
        "Dark mode": ["dark mode", "theme"],
    }.items():
        if _wants(text, kws) and extra not in features:
            features.append(extra)

    needs_auth = _wants(text, ["auth", "login", "sign", "role", "user"]) or "Authentication" in " ".join(features)
    needs_payments = _wants(text, ["payment", "stripe", "billing", "subscribe"])
    needs_realtime = _wants(text, ["real-time", "realtime", "websocket", "chat", "live"])

    assumptions = {
        "frontend": "React + Tailwind CSS + shadcn/ui",
        "backend": "FastAPI (Python)",
        "database": "SQLite (local-first)",
        "auth": "JWT-based authentication with roles" if needs_auth else "None",
        "ui_style": "Modern responsive dark-mode dashboard",
        "testing": "Unit + integration + E2E",
        "deployment": "Local dev server (Ollama-native)",
    }

    tech = {
        "frontend": assumptions["frontend"],
        "backend": assumptions["backend"],
        "database": assumptions["database"],
        "realtime": "WebSocket" if needs_realtime else "None",
    }

    ui_req = ["Responsive layout (desktop/tablet/mobile)", "Accessible semantic HTML",
              "Consistent design system", "Loading / empty / error states",
              "Reusable component library"]

    db_req = {"engine": "SQLite", "entities": profile["entities"],
              "migrations": "Versioned, checkpoint before schema changes"}

    api_req = [f"CRUD endpoints for {e}" for e in profile["entities"]]
    if needs_auth:
        api_req = ["POST /auth/login", "POST /auth/register", "GET /auth/me"] + api_req

    sec_req = ["Input validation", "Path traversal protection", "Secret redaction",
               "No hardcoded credentials", "CORS restrictions"]
    if needs_auth:
        sec_req += ["Password hashing (bcrypt)", "JWT expiry & refresh"]
    if needs_payments:
        sec_req += ["Never log payment secrets", "Server-side price validation"]

    test_req = ["Unit tests for services", "Integration tests for APIs",
                "E2E tests for critical flows", "Regression smoke tests"]

    return {
        "intent": text.strip(),
        "goal": f"Build a production-quality {profile['label']}.",
        "detected_profile": profile_key,
        "features": features,
        "technical_requirements": tech,
        "ui_requirements": ui_req,
        "database_requirements": db_req,
        "api_requirements": api_req,
        "security_requirements": sec_req,
        "testing_requirements": test_req,
        "assumptions": assumptions,
        "task_plan": decompose(profile_key, features, needs_auth),
    }


def decompose(profile_key, features, needs_auth):
    """Build an ordered task graph with dependencies."""
    tasks = []

    def add(title, deps, kind, parallel_safe=True):
        tasks.append({
            "id": len(tasks) + 1, "title": title, "kind": kind,
            "depends_on": deps, "parallel_safe": parallel_safe, "status": "pending",
        })

    add("Requirement analysis & assumptions", [], "planning", False)
    add("Architecture & tech-stack decision", [1], "architecture", False)
    add("Database schema design", [2], "database", False)
    if needs_auth:
        add("Authentication & authorization", [3], "backend", False)
    base = len(tasks)
    add("Backend API scaffolding", list(range(3, base + 1)), "backend", False)
    api_task = len(tasks)
    # One task per major feature (parallel-safe).
    feature_start = len(tasks)
    for f in features:
        if f in ("Authentication & roles", "Authentication",
                 "Authentication & authorization", "Responsive UI"):
            continue
        add(f"Implement: {f}", [api_task], "feature", True)
    add("Frontend application shell", [2], "frontend", True)
    add("Wire frontend to API (contract check)", list(range(feature_start + 1, len(tasks) + 1)), "integration", False)
    wire = len(tasks)
    add("Automated tests (unit/integration/e2e)", [wire], "testing", False)
    add("Security & performance audit", [wire], "audit", True)
    add("Regression protection", [wire + 1], "testing", False)
    add("Documentation generation", [wire], "docs", True)
    add("Final verification & report", [wire + 1, wire + 2], "verify", False)
    return tasks
