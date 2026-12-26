"""Shared model outputs, fake credentials and HTTP responses for offline tests."""

import json
from types import SimpleNamespace
from unittest.mock import Mock


PLAN = {"product_focus": "plan gardens", "engineer_focus": "highlight crops",
        "marketing_focus": "reach gardeners"}
APPROVED = {"acceptable": True, "reason": "Complete", "revision_needed": None}
REJECTED = {"acceptable": False, "reason": "Incomplete", "revision_needed": "Add seasons"}
SPEC = {
    "product_name": "Grow",
    "value_proposition": "Plan a garden",
    "personas": [
        {"name": "Jo", "role": "gardener", "pain_point": "Small plot"},
        {"name": "Sue", "role": "helper", "pain_point": "Poor timing"},
    ],
    "features": [{"name": f"Crop {n}", "description": "Care guide", "priority": n}
                 for n in range(1, 6)],
    "user_stories": ["Plan beds", "Track seasons", "Share a garden"],
}
PAGE = (
    '<main><header><h1>Grow your garden</h1><p>Plan beds</p>'
    '<a href="#features">Explore features</a></header><section id="features">'
    + "".join(f"<article><h2>Crop {n}</h2><p>Care guide</p></article>" for n in range(1, 6))
    + "</section></main>"
)
COPY = {
    "tagline": "Grow in every season",
    "description": "Plan your beds. See what to plant today.",
    "email_subject": "Get started with Grow",
    "email_body": "Reply for early access to Grow.",
    "social_posts": {"twitter": "Plan a garden", "linkedin": "Grow food", "instagram": "Plant today"},
}
HTML_OK = {"verdict": "pass", "issues": [], "comment": "All features covered",
           "headline_matches": True, "features_mentioned": True, "has_cta_button": True}
COPY_OK = {"verdict": "pass", "issues": [], "comment": "Looks good",
           "tagline_compelling": True, "has_clear_cta": True, "tone_appropriate": True}
NORMAL = [PLAN, SPEC, APPROVED, PAGE, COPY, APPROVED, HTML_OK, COPY_OK]


def completion(content, finish="stop"):
    if not isinstance(content, str):
        content = json.dumps(content)
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=message)])


CONFIG = {
    "GROQ_API_KEY": "offline", "GITHUB_REPO": "local/example", "GITHUB_TOKEN": "offline",
    "SENDGRID_API_KEY": "offline", "SENDGRID_FROM_EMAIL": "from@example.invalid",
    "SENDGRID_TO_EMAIL": "to@example.invalid", "SLACK_BOT_TOKEN": "offline",
}


def response(status, **data):
    return Mock(status_code=status, json=Mock(return_value=data))


def responses():
    return [
        response(200, default_branch="trunk"),
        response(200, object={"sha": "base"}),
        response(201),
        response(404),
        response(201, commit={"sha": "commit"}),
        response(201, number=1, html_url="https://github.com/local/example/issues/1"),
        response(201, number=2, html_url="https://github.com/local/example/pull/2"),
        response(201), response(201),  # Both QA comments
        response(202), response(200, ok=True), response(200, ok=True),
    ]
