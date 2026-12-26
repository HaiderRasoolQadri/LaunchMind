"""Generate, inspect and revise LaunchMind drafts. Publishing is opt-in."""

import argparse
import json
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

from launchmind import PROJECT_ROOT, publishing
from launchmind.agents.ceo_agent import revise
from launchmind.llm_utils import current_model
from launchmind.run_history import History, HistoryError, Launch
from launchmind.workflow import generate_draft

STARTUP_IDEA = "TutorConnect, a mobile app that connects students with local tutors"


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--idea", help="Startup idea with optional brand name")
    action.add_argument("--history", action="store_true", help="List recent local runs")
    action.add_argument("--show", metavar="ID", help="Show recorded steps and decisions")
    parser.add_argument("--json", action="store_true",
                        help="With --show, print the complete local run, including draft content")
    action.add_argument("--resume", metavar="ID", help="Continue interrupted generation locally")
    action.add_argument("--revise", metavar="ID", help="Create a new draft from an earlier run")
    parser.add_argument("--target", choices=["product", "engineer", "marketing"])
    parser.add_argument("--feedback", help="What the selected agent should change")
    parser.add_argument("--publish", action="store_true",
                        help="For a fresh run, create GitHub artifacts, send email and post to Slack")
    args = parser.parse_args(argv)
    if args.json and args.show is None:
        parser.error("--json requires --show")
    if args.revise is not None:
        if not args.target or not (args.feedback or "").strip():
            parser.error("--revise requires --target and --feedback")
    elif args.target is not None or args.feedback is not None:
        parser.error("--target and --feedback require --revise")
    if args.publish and (args.history or any(x is not None for x in (args.show, args.resume, args.revise))):
        parser.error("--publish is only available on a fresh run")
    if args.idea is not None and not args.idea.strip():
        parser.error("--idea cannot be blank")
    return args


def single_line(text):
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def show_run(run):
    print(f"{run.run_id}  {run.status}  {run.stage}  {run.model}")
    print("Idea:", single_line(run.idea))
    if run.parent_run_id:
        print(f"Parent: {run.parent_run_id}  Target: {run.target}")
        print("Feedback:", single_line(run.feedback))
    print(f"Spec version: {run.spec_version}  Product attempts: {run.product_attempts}  "
          f"QA rounds: {run.qa_attempts}")
    for event in run.events:
        print(f"{event.at}  {event.stage} -> {event.outcome}  {event.elapsed_ms} ms  "
              f"{single_line(event.detail)}")
    if run.error:
        print("Stopped:", single_line(run.error))
    if run.resumable:
        print(f"To continue an inactive run: python main.py --resume {run.run_id}")
    if run.stage in ("done", "publish"):
        print("Draft:", Path("drafts") / run.run_id)
    if run.receipts:
        print("Confirmed actions:", json.dumps(run.receipts))
    if run.status in ("publishing", "publish_failed"):
        print("Check remote services before retrying. Publication cannot be replayed.")


def select_launch(args, history):
    if args.resume is not None:
        run = history.load(args.resume)
        if not run.resumable:
            raise HistoryError("Run is closed. Use --show for details or --revise for a new draft.")
        run.record("resume", run.stage, f"Model: {current_model()}")
        run.model = current_model()
        return run
    if args.revise is not None:
        return revise(history.load(args.revise), args.target, args.feedback)
    return Launch(idea=(args.idea or STARTUP_IDEA).strip(), model=current_model())


def execute(args, history):
    if args.history:
        rows = history.recent()
        if not rows:
            print("No local runs yet.")
        for row in rows:
            print(f"{row['id']}  {row['updated']}  {row['status']:<14} {row['stage']:<18} "
                  f"{single_line(row['idea'])[:70]}")
        return 0
    if args.show is not None:
        run = history.load(args.show)
        if args.json:
            print(json.dumps(run.model_dump(), indent=2))
        else:
            show_run(run)
        return 0

    load_dotenv(PROJECT_ROOT / ".env")
    if args.publish:
        try:
            publishing.validate_config()
        except RuntimeError as exc:
            print(f"Configuration error: {exc}")
            return 1

    run = select_launch(args, history)
    return generate_draft(run, history, publish=args.publish)


def main(argv=None):
    args = parse_args(argv)
    try:
        with History() as history:
            return execute(args, history)
    except HistoryError as exc:
        print(f"History error: {exc}")
    except (sqlite3.Error, OSError):
        print("Local history is unavailable. Check permissions and disk space before retrying.")
    except KeyboardInterrupt:
        print("\nInterrupted. Use --history and --show to inspect the last checkpoint.")
        return 130
    return 1
