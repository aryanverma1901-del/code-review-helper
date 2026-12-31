# Runs the reviewer on the sample files and measures how well it does.
# Run from the project folder with: python -m eval.evaluate
#
# Scoring:
#   - A bug is "caught" if the review reports a bug on one of the lines
#     listed for that file in answers.json.
#   - A "false alarm" is any bug reported on a file that has no bug.
import json
import sys
from pathlib import Path

import openai

from app import config
from app.graph import run_review

SAMPLES_DIR = Path(__file__).parent / "samples"
ANSWERS_FILE = SAMPLES_DIR / "answers.json"


def main() -> None:
    if not config.OPENAI_API_KEY:
        sys.exit("OPENAI_API_KEY is missing from .env, so the review can't run.")

    answers = json.loads(ANSWERS_FILE.read_text())
    buggy_files = [name for name, a in answers.items() if a["has_bug"]]
    clean_files = [name for name, a in answers.items() if not a["has_bug"]]

    caught = 0  # buggy files where the known bug was found
    confirmed = 0  # ...and a sandbox test proved it
    false_alarm_files = 0  # correct files where any bug was reported
    false_alarms = 0  # total bugs reported on correct files
    other_reports = 0  # extra bugs reported on buggy files (not the known one)
    errors = 0  # files where the review itself failed

    print(f"Reviewing {len(answers)} samples...\n")
    for name, answer in answers.items():
        code = (SAMPLES_DIR / name).read_text()
        try:
            report = run_review(code)
        except (openai.OpenAIError, RuntimeError) as error:
            errors += 1
            print(f"  ERROR        {name}: {error}")
            continue

        if answer["has_bug"]:
            # Did any reported bug land on one of the expected lines?
            hits = [bug for bug in report.bugs if bug.line in answer["lines"]]
            other_reports += len(report.bugs) - len(hits)
            if hits:
                caught += 1
                if any(bug.status == "confirmed" for bug in hits):
                    confirmed += 1
                    result = "CAUGHT ✔✔"  # found and proven by a test
                else:
                    result = "CAUGHT ✔"  # found, not proven
            else:
                result = "MISSED"
        else:
            false_alarms += len(report.bugs)
            if report.bugs:
                false_alarm_files += 1
                result = "FALSE ALARM"
            else:
                result = "OK"

        lines = [bug.line for bug in report.bugs]
        print(f"  {result:12} {name:30} reported lines: {lines}")

    # Summary
    print("\nResults")
    print(f"  Bugs caught:     {caught}/{len(buggy_files)}")
    print(f"    confirmed:     {confirmed}/{len(buggy_files)} (proven by a sandbox test)")
    print(f"  False alarms:    {false_alarm_files}/{len(clean_files)} correct files flagged")
    print(f"                   ({false_alarms} bugs reported on correct code)")
    print(f"  Other reports:   {other_reports} extra bugs on buggy files")
    if errors:
        print(f"  Errors:          {errors} files could not be reviewed")


if __name__ == "__main__":
    main()
