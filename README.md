# LaunchMind

**Turn a startup idea into a product brief, a landing page, and launch copy with five AI agents.**

LaunchMind lets founders and product teams review a proposed launch before sharing it. A coordinator assigns work, checks the product brief, and sends specific issues back to the agent that can fix them. For example, you can ask for a shorter outreach email and keep the landing page you already approved.

<p align="center">
  <img src="launchmind/dashboard/static/agents.png" width="560" alt="The five LaunchMind agents, from left to right, CEO, Product, Engineer, Marketing and QA">
</p>

[Quick start](#quick-start) · [Agent workflow](#agent-workflow) · [Dashboard](#dashboard) · [Command line](#command-line) · [Publishing](#optional-publishing) · [Project structure](#project-structure) · [Limitations and future work](#limitations-and-future-work)

## What a launch produces

The included **TutorConnect** example starts with a single idea.

> A mobile app that connects students with local tutors for personalized learning.

The product brief identifies students and tutors as the two audiences. The landing page introduces the service with “Find the right tutor. Learn your way.” The outreach email asks learners to reply with the subject they want to study. The QA report explains how the page and copy match the brief.

Every successful generation saves four files under `drafts/<run_id>/`.

| File | Contents |
| --- | --- |
| `product_spec.json` | Product name, value proposition, two personas, five prioritized features and at least three user stories |
| `index.html` | A static landing page with a headline, a call to action and a section covering all five features |
| `marketing_result.json` | Tagline, description, email subject and body, plus drafts for Twitter, LinkedIn and Instagram |
| `qa_result.json` | Overall verdict, separate issues for the page and copy, and reviewer comments |

**Publishing is off by default.** The demo runs offline. Generating a new draft sends the idea and relevant working material to Groq and uses API quota. GitHub, SendGrid and Slack are optional.

## Quick start

Use Python 3.12. From the repository root, create a virtual environment and install the [pinned dependencies](requirements.txt).

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python dashboard.py
```

**macOS or Linux**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python dashboard.py
```

Open the [TutorConnect demo](http://127.0.0.1:8765/#overview/demo) and choose **Replay demo**. Pause the replay, select an agent, then expand the landing page. Once the run finishes, open **Review launch** to try approving the example or requesting changes.

The demo uses [sample data](launchmind/dashboard/demo/tutorconnect.json), a [sample page](launchmind/dashboard/demo/tutorconnect.html) and simulated timings. It needs no credentials after installation. Review decisions stay in the browser and reset on replay or refresh. The example cannot be published.

Press **Ctrl+C** to stop the server. If the default port is busy, run `python dashboard.py --port 8766` and open [the alternate address](http://127.0.0.1:8766/).

### Generate your own draft

1. Copy [.env.example](.env.example) to `.env` if you do not already have one. Keep existing credentials when upgrading.
2. Set `GROQ_API_KEY` in `.env`. The default `GROQ_MODEL` is `openai/gpt-oss-120b`. An alternative model must support plain text and JSON object responses.
3. Restart `python dashboard.py`, open the [dashboard](http://127.0.0.1:8765/), and choose **New launch**. Describe the product, its audience and the problem it solves.

For example, try “Grow, a gardening planner that helps apartment residents choose herbs for small, low-light balconies.”

## Agent workflow

The dashboard and command line share a [Python workflow](launchmind/workflow.py). It uses [Groq](launchmind/llm_utils.py) for model inference, Pydantic for structured responses and SQLite for recovery. Python code controls which agent runs, how often it can retry and when the workflow must stop.

| Agent | Responsibility |
| --- | --- |
| [CEO](launchmind/agents/ceo_agent.py) | Plans the launch, reviews the product brief and marketing copy, and routes revisions. |
| [Product](launchmind/agents/product_agent.py) | Defines the audience, priorities and user stories. Revises the brief when the CEO identifies gaps. |
| [Engineer](launchmind/agents/engineer_agent.py) | Generates restricted HTML from the approved brief. A renderer validates the structure and adds the page layout and styles. |
| [Marketing](launchmind/agents/marketing_agent.py) | Uses the same brief to write the product description, email and three social posts. |
| [QA](launchmind/agents/qa_agent.py) | Checks the page and copy separately, combines findings with the CEO's objections and returns a verdict. |

```mermaid
flowchart TD
    A[Startup idea] --> B[CEO plans the launch]
    B --> C[Product drafts the brief]
    C --> D{CEO approves?}
    D -->|Revise up to twice| C
    D -->|Yes| E[Engineer builds the landing page]
    E --> F[Marketing writes launch copy]
    F --> G[CEO reviews the copy]
    G --> H{QA checks page and copy}
    H -->|One revision round| I[Revise the affected outputs]
    I --> H
    H -->|Pass| J[Save four local files]
    D -->|Revisions exhausted| K[Stop for review]
    H -->|Issues remain| K
    J -->|Optional publication| L[GitHub pull request]
    L --> M[SendGrid email]
    M --> N[Slack updates]
```

The agents run sequentially. Each launch has its own [message bus](launchmind/message_bus.py). Messages include a run ID, sender, recipient, timestamp and parent message ID, so a reviewer can trace an output back to the request that produced it.

The product brief can go through two automatic revisions. The page and marketing copy share one additional revision round. The page renderer checks the product name, feature headings and internal link, and rejects scripts and unexpected attributes. A failed required check overrides a model's passing verdict. Empty, malformed or truncated responses block publication.

## Dashboard

| View | What you can do |
| --- | --- |
| **Overview** | Follow agent progress, select an agent to inspect its work, open the activity log, preview the page and download individual files. |
| **Run history** | Search by idea, ID or status. Inspect saved decisions, resume an inactive run or request a revision. |
| **Integrations** | Check which settings are present for Groq, GitHub, SendGrid and Slack. This view does not test credentials or service availability. |

For a generated draft, **Approve draft** records your decision locally. **Request changes** creates a separate run with your feedback and a link to the original. The original output files remain available for comparison.

The [Python server](launchmind/dashboard/server.py) listens on `127.0.0.1`. The [interface](launchmind/dashboard/static/) uses HTML, CSS and JavaScript with [local artwork](docs/artwork.md) and requires no frontend build step. Landing pages open in a sandboxed frame.

## Command line

Run the [command line](launchmind/cli.py) with `python main.py` from the repository root to share history with the dashboard. Choose one of these commands to generate a new draft through Groq. The first uses the default TutorConnect idea. The second supplies a custom idea.

```sh
python main.py
python main.py --idea "Grow, a gardening planner for people with small balconies"
```

The CLI prints the run ID before generation. Replace `RUN_ID` with the full ID from that output or the history list.

| Command | Purpose |
| --- | --- |
| `python main.py --history` | List the 20 most recently updated runs. |
| `python main.py --show RUN_ID` | Inspect decisions, timings, errors, draft location and confirmed publication actions. |
| `python main.py --show RUN_ID --json` | Print the complete checkpoint, including the agent messages and draft content. |
| `python main.py --resume RUN_ID` | Continue an unfinished run from its last checkpoint in draft mode. |
| `python main.py --help` | List the available options and revision targets. |

### Resume or revise

**Resume** keeps the same ID and continues unfinished work. If the page review succeeded before a copy review was interrupted, only the copy review needs to run again. Check that the original process has stopped before resuming, especially when a run still says `running`. A repeated model call may consume additional quota.

**Revise** creates a new run linked to a completed or stopped run. For example, to change the audience of the email while keeping the existing page, use the following command.

```sh
python main.py --revise RUN_ID --target marketing --feedback "Focus the email on first-time herb growers."
```

| Target | What changes |
| --- | --- |
| `marketing` | Rewrites the copy using the approved brief and existing page. |
| `engineer` | Revises the page using the approved brief and existing copy. |
| `product` | Revises the brief, then regenerates the page and copy after the CEO approves the new version. |

Every revision goes through QA. If the original brief never passed review, choose `product`. After the automatic revision limit is reached, provide new feedback with `--revise`. A stopped run cannot be resumed.

### Storage and privacy

[Run history](launchmind/run_history.py) uses SQLite to save checkpoints in `.launchmind/history.sqlite3`. It records the idea, model, agent messages, intermediate work, review decisions, timing and publication receipts. Version checks prevent an older process from overwriting a newer checkpoint.

- History inspection and the demo work offline. Generation and revisions use the configured [Groq client](launchmind/llm_utils.py).
- The CLI stores history and drafts under its working directory. The dashboard uses the repository root. Avoid editing the same run from both interfaces at once.
- Git ignores `.env`, `.launchmind/` and `drafts/`. The database and generated files are unencrypted. Keep private data out of prompts and treat full JSON exports as private.
- If a draft folder contains edited files, LaunchMind stops before overwriting them. Older drafts without a checkpoint can still be opened as files but cannot be resumed.

## Optional publishing

**Live publishing creates external records and sends messages.** Check the repository, recipient and Slack channel before enabling it. Both interfaces use the same [publisher](launchmind/publishing.py), with different approval rules.

| Interface | How publication starts |
| --- | --- |
| Dashboard | Start `python dashboard.py --allow-publish`. Approve a draft that passed QA, then select **View approval** → **Publish** and type `PUBLISH` to confirm. The server checks the saved files against the reviewed draft. |
| CLI | Add `--publish` to a fresh generation. Publication starts automatically after the agent reviews pass and the draft is saved. **There is no separate human confirmation prompt.** The flag cannot be combined with inspection, resume or revision commands. |

Set these values in `.env` for live publication.

| Setting | Use |
| --- | --- |
| `GITHUB_REPO` | Target `owner/repository` with an existing default branch |
| `GITHUB_TOKEN` | Repository token with write access to contents, issues and pull requests |
| `GITHUB_EMAIL` | Optional commit author email address |
| `SENDGRID_API_KEY` | API key with mail sending access |
| `SENDGRID_FROM_EMAIL` | Verified sender address |
| `SENDGRID_TO_EMAIL` | One authorized recipient |
| `SLACK_BOT_TOKEN` | Bot token with permission to post messages in the target channel |
| `SLACK_CHANNEL` | Optional channel ID or name, defaulting to `#launches` |

The publisher contacts three services in order.

1. On **GitHub**, LaunchMind creates a branch, commits the reviewed `index.html`, opens an issue and linked pull request, and adds two QA comments. The pull request stays open for human review.
2. It submits the reviewed plain-text email to **SendGrid**. Acceptance does not guarantee inbox delivery.
3. It posts a launch announcement and a summary with links to the pull request and issue in **Slack**.

If publication stops, inspect the activity log or run `python main.py --show RUN_ID`. Each confirmed action has a receipt. A timeout can occur after a service has acted, so check the external services before starting another launch. LaunchMind blocks automatic replay of a publication attempt. Previously completed actions remain in place.

## Project structure

Run [main.py](main.py) or [dashboard.py](dashboard.py) from the repository root. Both entry points use the same [application package](launchmind/).

```text
launchmind/
├── main.py                    CLI entry point
├── dashboard.py               Dashboard entry point
├── launchmind/
│   ├── agents/                CEO, Product, Engineer, Marketing and QA
│   ├── dashboard/
│   │   ├── server.py          Local HTTP server and review controls
│   │   ├── static/            Interface, styles, scripts and agent portraits
│   │   └── demo/              TutorConnect example and illustration
│   ├── cli.py                 Commands and arguments
│   ├── workflow.py            Shared generation, saving and publication
│   ├── llm_utils.py           Groq client and model response validation
│   ├── message_bus.py         Agent messages and their relationships
│   ├── run_history.py         SQLite checkpoints and run state
│   └── publishing.py          GitHub, SendGrid and Slack clients
├── tests/                     Offline tests and shared fixtures
├── docs/                      Artwork notes and course screenshots
├── .env.example               Configuration template
├── .gitignore                 Local files excluded from Git
├── requirements.txt           Pinned Python dependencies
└── README.md                  Project guide
```

For a Python integration, import the coordinator with `from launchmind.agents import ceo_agent`. Calling `ceo_agent.run(idea)` directly keeps the run in memory unless you provide a checkpoint callback. The CLI and dashboard handle persistence automatically.

## Tests

```sh
python -m unittest discover -v
```

The [test suite](tests/) uses scripted Groq responses, simulated external services and temporary local storage. It covers agent handoffs, malformed responses, revision limits, recovery at each model step, dashboard routes, approvals and partial publication failures. Dashboard tests require local loopback access. The suite needs no live credentials or internet connection after installation.

## Limitations and future work

| Current limitation | Possible improvement |
| --- | --- |
| Agents run sequentially and the dashboard handles one active job at a time. | Run independent page and marketing tasks concurrently after brief approval. Measure latency and quota use against the sequential workflow. |
| Model reviews can miss factual errors or weak copy. The automated tests use scripted responses. | Evaluate generated drafts across a fixed set of startup ideas using human ratings, factual checks, cost and completion time. |
| The landing page is static. It has no signup backend or automatic deployment. Social posts remain drafts. | Add optional deployment previews, browser accessibility checks and explicit approval for any additional publishing channels. |
| The dashboard has no login. History is local and unencrypted. | Add authenticated workspaces, access controls, retention settings and protected storage before supporting shared use. |
| A partial publication can leave a pull request open or an email already sent. | Reconcile saved receipts with provider records and offer recovery for individual actions that can be safely retried. |

## Course project and contributors

LaunchMind began as an MS Agentic AI course project. The [original submission](https://github.com/HaiderRasoolQadri/launchmind/tree/9dbc9118fcc03475b0a354c8dff8ecbae6870317) demonstrated TutorConnect. Its [issue](https://github.com/HaiderRasoolQadri/launchmind/issues/33), [pull request and QA comments](https://github.com/HaiderRasoolQadri/launchmind/pull/34), [landing page source](https://github.com/HaiderRasoolQadri/launchmind/blob/agent-landing-page-1775900586/index.html) and [Slack screenshot](docs/images/tutorconnect-slack.png) document that original run.

| Contributor | Original responsibilities |
| --- | --- |
| Haider Rasool Qadri | CEO and Engineer agents, orchestration, GitHub integration and HTML generation |
| Talha Aslam | Product and Marketing agents, product specification, email, Slack and social copy |
| Muhammad Ahmer | QA agent, HTML and copy review, PR comments and verdicts |
