"""Review the exact page and copy intended for publication."""

from typing import Literal

from llm_utils import Response, generate


class Review(Response):
    verdict: Literal["pass", "fail"]
    issues: list[str]
    comment: str


class HTMLReview(Review):
    headline_matches: bool
    features_mentioned: bool
    has_cta_button: bool


class CopyReview(Review):
    tagline_compelling: bool
    has_clear_cta: bool
    tone_appropriate: bool


def check(review, criteria):
    # A model's "pass" cannot override failed mandatory checks or reported issues.
    issues = review["issues"].copy()
    for field, instruction in criteria.items():
        if not review[field]:
            issues.append(instruction)
    if review["verdict"] == "fail" and not issues:
        issues.append(review["comment"])
    return issues


def run(task_message):
    payload = task_message["payload"]
    spec = payload["product_spec"]
    engineer = payload["engineer_result"]
    copy = payload["marketing_result"]
    name = spec["product_name"].casefold()
    html_issues = engineer["issues"].copy()
    if html_issues:
        html_comment = html_issues[0]
    else:
        html_review = generate(
            HTMLReview,
            "Review the full HTML against the product brief. Check the headline, every "
            "feature and whether the link accurately describes its action. Report blockers "
            "in issues. Use an empty list only when all checks pass.",
            product_spec=spec, html=engineer["html_preview"],
        )
        html_comment = html_review["comment"]
        html_issues += check(html_review, {
            "headline_matches": "Align the headline with the approved product.",
            "features_mentioned": "Explain all approved features.",
            "has_cta_button": "Provide a clear link to the features section.",
        })

    copy_review = generate(
        CopyReview,
        "Review the tagline, description, email and social posts against the approved "
        "brief. Check brand consistency, tone and an actionable email CTA. List blockers "
        "in issues. Use an empty list only when all checks pass.",
        product_spec=spec, marketing=copy,
    )
    copy_issues = check(copy_review, {
        "tagline_compelling": "Improve the tagline.",
        "has_clear_cta": "Give the recipient a clear next step.",
        "tone_appropriate": "Match the audience's tone.",
    })
    if any(name not in copy[key].casefold() for key in ("email_subject", "email_body")):
        copy_issues.append("Use the exact product name in both the email subject and body.")

    return {
        "overall_verdict": "fail" if html_issues or copy_issues else "pass",
        "html_issues": html_issues,
        "copy_issues": copy_issues,
        "html_comment": html_comment,
        "copy_comment": copy_review["comment"],
    }
