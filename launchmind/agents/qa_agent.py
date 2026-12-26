"""Review the exact page and copy intended for publication."""

from typing import Literal

from launchmind.llm_utils import Response, generate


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


def review_html(payload):
    spec = payload["product_spec"]
    engineer = payload["engineer_result"]
    html_issues = engineer["issues"].copy()
    if html_issues:
        html_comment = html_issues[0]
    else:
        html_review = generate(
            HTMLReview,
            "Review the full HTML against the product brief. Check the headline, every "
            "feature, any requested changes and whether the link accurately describes its action. Report blockers "
            "in issues. Use an empty list only when all checks pass.",
            product_spec=spec, html=engineer["html_preview"],
            previous_issues=payload.get("html_issues", []),
            requested_changes=payload.get("html_feedback"),
        )
        html_comment = html_review["comment"]
        html_issues += check(html_review, {
            "headline_matches": "Align the headline with the approved product.",
            "features_mentioned": "Explain all approved features.",
            "has_cta_button": "Provide a clear link to the features section.",
        })

    return {"html_issues": html_issues, "html_comment": html_comment}


def review_copy(payload):
    spec = payload["product_spec"]
    copy = payload["marketing_result"]
    name = spec["product_name"].casefold()
    copy_review = generate(
        CopyReview,
        "Review the tagline, description, email and social posts against the approved "
        "brief. Check brand consistency, requested changes, tone and an actionable email CTA. List blockers "
        "in issues. Use an empty list only when all checks pass.",
        product_spec=spec, marketing=copy, previous_issues=payload.get("copy_issues", []),
        requested_changes=payload.get("copy_feedback"),
    )
    copy_issues = check(copy_review, {
        "tagline_compelling": "Improve the tagline.",
        "has_clear_cta": "Give the recipient a clear next step.",
        "tone_appropriate": "Match the audience's tone.",
    })
    if any(name not in copy[key].casefold() for key in ("email_subject", "email_body")):
        copy_issues.append("Use the exact product name in both the email subject and body.")

    copy_issues.extend(payload.get("marketing_objections", []))
    return {"copy_issues": list(dict.fromkeys(copy_issues)), "copy_comment": copy_review["comment"]}


def run(task_message, html_review=None):
    payload = task_message["payload"]
    if html_review is None:
        html_review = review_html(payload)
    report = {**html_review, **review_copy(payload)}
    report["overall_verdict"] = "fail" if report["html_issues"] or report["copy_issues"] else "pass"
    return report
