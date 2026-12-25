"""LaunchMind command line. Default to draft generation with no external writes."""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

import publishing
from agents.ceo_agent import run as run_ceo

STARTUP_IDEA = "TutorConnect, a mobile app that connects students with local tutors"


def save_draft(result):
    folder = Path("drafts") / result["run_id"]
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "index.html").write_text(
        result["engineer_result"]["html_preview"], encoding="utf-8", newline="\n"
    )
    for key in ("product_spec", "marketing_result", "qa_result"):
        (folder / f"{key}.json").write_text(
            json.dumps(result[key], indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idea", default=STARTUP_IDEA, help="Startup idea with optional brand name")
    parser.add_argument("--publish", action="store_true",
                        help="After review, create GitHub artifacts, send email and post to Slack")
    args = parser.parse_args(argv)
    load_dotenv(Path(__file__).with_name(".env"))
    if args.publish:
        try:
            publishing.validate_config()
        except RuntimeError as exc:
            print(f"Configuration error: {exc}")
            return 1

    print("Generating and reviewing launch materials...")
    result = run_ceo(args.idea)
    if result["status"] != "ready":
        print(f"{result['status']}: {result['error']}")
        return 1

    try:
        folder = save_draft(result)
    except OSError:
        print("Could not save the draft. Publishing blocked.")
        return 1
    print(f"Reviewed draft saved to {folder}")
    if not args.publish:
        print("Draft only. No GitHub, email or Slack actions.")
        return 0

    try:
        publishing.publish(result)
    except RuntimeError as exc:
        print(f"Publishing stopped: {exc}")
        print("Confirmed actions:", json.dumps(result["receipts"]))
        return 1
    print("Published:", json.dumps(result["receipts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
