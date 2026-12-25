# LaunchMind

LaunchMind turns a startup idea into a product brief, a static landing page, and marketing drafts. Five Python agents share the work. The default command saves reviewed files locally. **Publishing is opt-in.**

LaunchMind began as an MS Agentic AI course project. [The original submission](https://github.com/HaiderRasoolQadri/launchmind/tree/9dbc9118fcc03475b0a354c8dff8ecbae6870317) used TutorConnect, a mobile app for finding local tutors.

## Upgrading from the course version

1. Activate your Python 3.12 environment and run `python -m pip install -r requirements.txt` to update the dependencies.
2. Keep your existing `.env`. Compare it with [.env.example](.env.example) and add any missing settings. Leave `GROQ_MODEL` unset to use the new default.
3. Run `python -m unittest discover -v` to check the installation offline.
4. Check any scripts that call `python main.py`. They now save local drafts. Only add [`--publish`](#optional-live-publishing) when you intend to create GitHub artifacts, send email and post to Slack.

## Quick start

Use Python 3.12. From the repository root, create a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate` instead.

### Run the tests without credentials

```sh
python -m unittest discover -v
```

The suite exercises the five agents with scripted Groq responses, tests the SDK against a mock transport, and simulates publication failures. It requires no network access after installation.

### Generate a local draft

Copy [.env.example](.env.example) to `.env` if you do not already have one. In PowerShell, use `Copy-Item .env.example .env`. Set `GROQ_API_KEY`. The remaining integration credentials are optional for drafts.

```sh
python main.py
python main.py --idea "Grow, a gardening planner for people with small balconies"
```

Each command starts a new run. Draft mode sends the idea and generated content to Groq and uses your API quota. It makes no GitHub, SendGrid or Slack requests. The default example is TutorConnect.

A successful draft produces four files in `drafts/<run_id>/`, which Git ignores.

| File | What to inspect |
| --- | --- |
| `product_spec.json` | Approved product name, value proposition, personas, five features and user stories |
| `index.html` | Open in your browser. The main link takes you to the feature cards. |
| `marketing_result.json` | Tagline, description, email subject and body, and three social drafts |
| `qa_result.json` | Overall verdict, issues and reviewer comments |

The default `GROQ_MODEL` is `openai/gpt-oss-120b`. If you use another model, choose one that supports text and JSON object responses. Groq [retired the previous Llama default for free and developer accounts](https://console.groq.com/docs/deprecations). See the [current model catalog](https://console.groq.com/docs/models).

## How a launch works

```mermaid
flowchart TD
    A[Startup idea] --> B[CEO assigns tasks]
    B --> C[Product drafts a brief]
    C --> D{CEO approves?}
    D -->|Revise up to twice| C
    D -->|Yes| E[Approved spec version]
    E --> F[Engineer generates markup]
    E --> G[Marketing drafts copy]
    F --> H[Static checks and QA]
    G --> H
    H -->|One targeted revision| I[Responsible agent or agents]
    I --> H
    H -->|Checks pass| J[Save local draft]
    J -->|Only with --publish| K[GitHub PR and reviews]
    K --> L[SendGrid email]
    L --> M[Slack announcement and summary]
    D -->|Budget exhausted| N[Stop]
    H -->|Unresolved issues| N
```

The CEO calls agents synchronously. Each run has an isolated [message bus](message_bus.py) with message IDs, parent IDs, timestamps and a run ID. The diagram shows dependencies. Engineering and Marketing execute in sequence.

### Phase 1 changes

- Product returns drafts to the CEO. Only the approved version goes to both creators and QA. Rejected versions cannot remain in a shared queue.
- Pydantic validates model responses. An empty, malformed, or truncated answer blocks publishing. No fallback can silently approve a draft.
- Engineering generates an HTML fragment. The renderer checks its structure, feature headings, product name and working internal link before adding a fixed page shell and CSS. It rejects scripts, extra attributes and external links.
- QA receives the full page and all marketing drafts. A failed required check overrides a model's passing verdict. Revisions include the previous artifact and issues, and only the responsible creator regenerates it.
- Publishing reuses the reviewed page and email. Requests have timeouts, keep certificate verification enabled and stop on failure. Emails use the SendGrid HTTP API with plain text. The console omits credentials, recipient addresses and generated email content.
- The CLI returns a nonzero exit code when generation, review, local saving or publishing fails. A rejected review never produces a success announcement.

## Optional live publishing

**This command creates real external artifacts and sends messages.** Use a dedicated test repository, an authorized inbox and a Slack channel where your bot can post.

| Variable | Purpose |
| --- | --- |
| `GITHUB_REPO` | Your own `owner/repository` with an existing default branch |
| `GITHUB_TOKEN` | Token scoped to that repository with contents, issues and pull requests write access |
| `GITHUB_EMAIL` | Optional commit author address |
| `SENDGRID_API_KEY` | API key with mail sending access |
| `SENDGRID_FROM_EMAIL` | Verified sender |
| `SENDGRID_TO_EMAIL` | One authorized recipient |
| `SLACK_BOT_TOKEN` | Bot token with message posting access |
| `SLACK_CHANNEL` | Channel ID or name, defaults to `#launches` |

```sh
python main.py --idea "Grow, a gardening planner for people with small balconies" --publish
```

This generates a **new** draft, runs all checks, saves it locally, then publishes automatically if approved. It does not publish a previous draft. The workflow creates a branch, commits `index.html`, opens an issue and linked PR, and posts two QA comments. It then submits the email to SendGrid and posts an announcement and summary to Slack. SendGrid acceptance does not establish inbox delivery. Check [SendGrid trial and pricing details](https://www.twilio.com/en-us/products/email-api/pricing) before live use.

If publication stops, inspect the confirmed actions printed by the CLI and check the remote services before retrying. Previously completed actions are not rolled back. A new invocation can create duplicate artifacts or messages.

## Scope and limitations

The output is a static page preview. LaunchMind does not merge PRs, deploy a website, implement a backend, collect signups, or post to social networks. Semantic review still depends on the model. The message history is in memory for one run. There is no persistent resume or human approval dashboard.

## Original course demonstration

These artifacts document the original run before the Phase 1 fixes.

- [Issue #33](https://github.com/HaiderRasoolQadri/launchmind/issues/33)
- [PR #34 and the original QA comments](https://github.com/HaiderRasoolQadri/launchmind/pull/34)
- [Generated landing page source](https://github.com/HaiderRasoolQadri/launchmind/blob/agent-landing-page-1775900586/index.html)

![Original TutorConnect Slack announcement and launch summary](image.png)

## Course team

| Name | Original responsibilities |
| --- | --- |
| Haider Rasool Qadri | CEO and Engineer agents, orchestration, GitHub integration and HTML generation |
| Talha Aslam | Product and Marketing agents, product specification, email, Slack and social copy |
| Muhammad Ahmer | QA agent, HTML and copy review, PR comments and verdicts |
