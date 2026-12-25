"""External writes for approved launches. Do not retry potentially delivered writes."""

import base64
import os
import re
from urllib.parse import quote

import requests


def validate_config():
    required = (
        "GITHUB_REPO", "GITHUB_TOKEN", "SLACK_BOT_TOKEN",
        "SENDGRID_API_KEY", "SENDGRID_FROM_EMAIL", "SENDGRID_TO_EMAIL",
    )
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        raise RuntimeError("Missing publishing settings: " + ", ".join(missing))
    if not re.fullmatch(r"[\w-]+/[\w.-]+", os.environ["GITHUB_REPO"], re.ASCII):
        raise RuntimeError("GITHUB_REPO must be owner/repository.")
    for name in ("SENDGRID_FROM_EMAIL", "SENDGRID_TO_EMAIL"):
        if not re.fullmatch(r"[^@\s,]+@[^@\s,]+", os.environ[name]):
            raise RuntimeError(f"Configure one email address in {name}.")


def request(step, method, url, token, expected, **kwargs):
    try:
        response = requests.request(
            method, url, headers={"Authorization": f"Bearer {token}"},
            timeout=(5, 30), allow_redirects=False, **kwargs,
        )
    except requests.RequestException:
        raise RuntimeError(f"{step} request failed. Check remote state before retrying.") from None
    if response.status_code not in expected:
        raise RuntimeError(f"{step} failed (HTTP {response.status_code}).")
    if response.status_code in (202, 404):
        return None
    try:
        data = response.json()
    except ValueError:
        raise RuntimeError(f"{step} returned invalid JSON.") from None
    if not isinstance(data, dict):
        raise RuntimeError(f"{step} returned an unexpected response.")
    return data


def publish_github(result, confirm):
    repo = os.environ["GITHUB_REPO"]
    root = f"https://api.github.com/repos/{repo}"
    token = os.environ["GITHUB_TOKEN"]

    def github(step, method, path, expected=(200,), **kwargs):
        return request(step, method, root + path, token, expected, **kwargs)

    def artifact(data, kind):
        number = data.get("number")
        if type(number) is not int or number < 1:
            raise RuntimeError(f"GitHub returned no usable {kind} number.")
        expected = f"https://github.com/{repo}/{kind}/{number}"
        if str(data.get("html_url")).casefold() != expected.casefold():
            raise RuntimeError(f"GitHub returned an unexpected {kind} URL.")
        return data["html_url"]

    spec = result["product_spec"]
    branch = "agent-landing-page-" + result["run_id"][:12]
    title = f"{spec['product_name']} landing page"
    base = github("Repository lookup", "GET", "")["default_branch"]
    ref = github("Branch lookup", "GET", "/git/ref/heads/" + quote(base, safe="/"))
    sha = ref["object"]["sha"]
    github("Branch creation", "POST", "/git/refs", (201,),
           json={"ref": f"refs/heads/{branch}", "sha": sha})
    confirm("branch", branch)

    existing = github("Page lookup", "GET", "/contents/index.html", (200, 404),
                      params={"ref": branch})
    page = result["engineer_result"]["html_preview"]
    commit = {
        "message": f"Generate {title}",
        "author": {"name": "EngineerAgent", "email": os.getenv("GITHUB_EMAIL") or "agent@launchmind.ai"},
        "content": base64.b64encode(page.encode()).decode(),
        "branch": branch,
    }
    if existing is not None:
        commit["sha"] = existing["sha"]
    changed = github("Page commit", "PUT", "/contents/index.html", (200, 201), json=commit)
    if not changed["commit"]["sha"]:
        raise RuntimeError("GitHub did not confirm the commit.")
    confirm("commit", changed["commit"]["sha"])

    features = "\n".join("- " + feature["name"] for feature in spec["features"])
    issue = github("Issue creation", "POST", "/issues", (201,), json={
        "title": title, "body": f"{spec['value_proposition']}\n\nRequired features\n{features}",
    })
    confirm("issue_url", artifact(issue, "issues"))
    pr = github("Pull request", "POST", "/pulls", (201,), json={
        "title": title, "head": branch, "base": base,
        "body": f"Adds a static landing page with five features.\n\nCloses #{issue['number']}",
    })
    confirm("pr_url", artifact(pr, "pull"))
    qa = result["qa_result"]
    for label, key in (("HTML", "html_comment"), ("Marketing", "copy_comment")):
        github(f"{label} review", "POST", f"/issues/{pr['number']}/comments", (201,),
               json={"body": f"**{label} review · PASS**\n\n{qa[key]}"})
        confirm(key, "posted")


def send_email(copy):
    request(
        "SendGrid", "POST", "https://api.sendgrid.com/v3/mail/send",
        os.environ["SENDGRID_API_KEY"], (202,),
        json={
            "from": {"email": os.environ["SENDGRID_FROM_EMAIL"]},
            "personalizations": [{"to": [{"email": os.environ["SENDGRID_TO_EMAIL"]}]}],
            "subject": copy["email_subject"],
            "content": [{"type": "text/plain", "value": copy["email_body"]}],
        },
    )


def post_slack(text):
    # Plain text blocks prevent model output from creating Slack mentions or links.
    response = request(
        "Slack", "POST", "https://slack.com/api/chat.postMessage",
        os.environ["SLACK_BOT_TOKEN"], (200,),
        json={
            "channel": os.getenv("SLACK_CHANNEL") or "#launches",
            "blocks": [{"type": "section", "text": {"type": "plain_text", "text": text}}],
        },
    )
    if response.get("ok") is not True:
        raise RuntimeError("Slack rejected the message. Check bot access and channel.")


def publish(result, on_receipt=None):
    if result["status"] != "ready" or result["qa_result"]["overall_verdict"] != "pass":
        raise RuntimeError("Only reviewed drafts can be published.")
    validate_config()

    def confirm(key, value):
        result["receipts"][key] = value
        if on_receipt:
            on_receipt(key, value)

    # A timeout may follow a successful write. Never blindly resubmit the same run.
    result["status"] = "publishing"
    try:
        _publish_once(result, confirm)
    except RuntimeError:
        result["status"] = "failed"
        raise
    result["status"] = "published"


def _publish_once(result, confirm):
    receipts = result["receipts"]
    try:
        publish_github(result, confirm)
    except (KeyError, TypeError) as exc:
        raise RuntimeError("GitHub returned incomplete metadata. Inspect the repository.") from exc

    copy = result["marketing_result"]
    send_email(copy)
    confirm("email", "accepted")
    name = result["product_spec"]["product_name"]
    post_slack(f"{name} — {copy['tagline']}\n{copy['description']}\n{receipts['pr_url']}")
    confirm("announcement", "posted")
    post_slack(
        f"LaunchMind completed {name}. QA passed. Email accepted by SendGrid.\n"
        f"PR: {receipts['pr_url']}\nIssue: {receipts['issue_url']}"
    )
    confirm("summary", "posted")
