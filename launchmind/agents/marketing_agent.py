"""Prepare a single set of drafts. Delivery happens only after all reviews."""

from pydantic import Field

from launchmind.llm_utils import Response, generate


class SocialPosts(Response):
    twitter: str = Field(max_length=280)
    linkedin: str
    instagram: str


class MarketingCopy(Response):
    tagline: str = Field(max_length=120)
    description: str = Field(max_length=1000)
    email_subject: str = Field(max_length=150, pattern=r"^[^\r\n]+$")
    email_body: str
    social_posts: SocialPosts


def run(task_message):
    return generate(
        MarketingCopy,
        "Write a short tagline, two-sentence description, three social drafts and a "
        "plain-text outreach email under 150 words. Use the exact approved product name "
        "in the email subject and body. Include a clear call to action, such as replying "
        "for early access. Do not invent URLs, download availability or contact details. "
        "Address any review issues using the previous draft.",
        **task_message["payload"],
    )
