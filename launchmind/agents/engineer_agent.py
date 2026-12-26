"""Generate semantic landing-page markup without running model-supplied code."""

import json
from html import escape
from xml.etree import ElementTree as ET

from launchmind.llm_utils import ask_groq


STYLE = """
body { margin: 0; color: #18233b; background: #f4f7fb; font: 1.1rem/1.6 system-ui }
main { max-width: 68rem; margin: auto; padding: 3vw; overflow-wrap: anywhere }
header { padding: 6vw 4vw; background: #172844; color: white; border-radius: 1rem }
h1 { font-size: clamp(2rem, 6vw, 4.5rem); line-height: 1.1; margin: 0 }
header p { max-width: 55ch }
a { display: inline-block; padding: .7rem 1rem; border-radius: .5rem;
    background: #72efbc; color: #122b2d; font-weight: bold }
section { display: grid; gap: 1rem; margin: 2rem auto;
          grid-template-columns: repeat(auto-fit, minmax(min(19rem, 100%), 1fr)) }
article { background: white; padding: 1.5rem; border-radius: 1rem }
h2 { margin: 0; font-size: 1.3rem }
"""


def render_page(markup, spec):
    # Parse only a small, static subset and serialize it again. Never publish raw HTML.
    if "<!" in markup or "<?" in markup:
        raise ValueError("Return only a main element without declarations.")
    try:
        root = ET.fromstring(markup)
    except ET.ParseError:
        raise ValueError("Return complete markup with balanced tags and escaped ampersands.") from None

    if root.tag != "main" or [node.tag for node in root] != ["header", "section"]:
        raise ValueError("Use a main element containing a header and a features section.")
    header, section = root
    if [node.tag for node in header] != ["h1", "p", "a"]:
        raise ValueError("Include a headline, subheading and clickable feature link.")
    if spec["product_name"].casefold() not in (header[0].text or "").casefold():
        raise ValueError("Use the approved product name in the headline.")
    if header[2].attrib != {"href": "#features"} or section.attrib != {"id": "features"}:
        raise ValueError("Link the call to action to the actual #features section.")
    features = spec["features"]
    if len(section) != len(features):
        raise ValueError("Include every feature in the approved brief.")
    for card, feature in zip(section, features):
        if card.tag != "article" or [node.tag for node in card] != ["h2", "p"]:
            raise ValueError("Use an article with one h2 and one paragraph per feature.")
        if (card[0].text or "").strip() != feature["name"]:
            raise ValueError("Use the exact approved feature names in the supplied order.")
    for node in root.iter():
        if node.tag not in {"main", "header", "section", "article", "h1", "h2", "p", "a"}:
            raise ValueError("Only the requested static elements are allowed.")
        if node not in (header[2], section) and node.attrib:
            raise ValueError("Remove extra attributes, including event handlers.")
        if node.tag in {"h1", "h2", "p", "a"} and (len(node) or not (node.text or "").strip()):
            raise ValueError("Use nonempty plain text in all headings, paragraphs and links.")

    name = escape(spec["product_name"])
    body = ET.tostring(root, encoding="unicode", method="html")
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{name}</title><style>{STYLE}</style></head>"
        f"<body>{body}</body></html>"
    )


def run(task_message):
    payload = task_message["payload"]
    prompt = """Create the English landing page for the approved brief. Fix any supplied issues.
Return only XML-compatible HTML using this exact structure. Escape & as &amp;.
<main><header><h1>Short headline with product name</h1><p>Value proposition</p>
<a href="#features">Explore features</a></header><section id="features">
<article><h2>Exact feature name</h2><p>Benefit</p></article>
</section></main>
Repeat the article for every feature in order. No other tags, attributes or markdown.
Data:
"""
    source = ask_groq(prompt + json.dumps(payload))
    try:
        page = render_page(source, payload["product_spec"])
    except ValueError as exc:
        # Keep invalid markup as revision context only. Never render it as a page.
        return {"source": source, "html_preview": "", "issues": [str(exc)]}
    return {"source": source, "html_preview": page, "issues": []}
