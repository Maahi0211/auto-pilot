"""Run one task, written in plain words, against a local git repository.

A development tool for milestone M2. It will be replaced by `ap run`. It never changes
the repository you point it at: the result is a patch file.

    .tools/bin/uv run python scripts/run_task.py --demo
    .tools/bin/uv run python scripts/run_task.py --repo /path/to/repo "what to do"
    .tools/bin/uv run python scripts/run_task.py --resume RUN_ID
"""

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from autopilot_contracts.events import EventEnvelope
from autopilot_engine.providers.claude import ClaudeCodeProvider
from autopilot_engine.workflow.runner import ImplementationRunner, Result
from autopilot_engine.workspace import WorkspaceError

ROOT = Path(__file__).resolve().parent.parent
DEMO_TASK = "average([]) crashes with ZeroDivisionError. Make it return 0 for an empty list."
STEPS = {
    "baseline": "Checking the tests pass before any change",
    "analyse": "Claude is reading the task and the code",
    "plan": "Claude is writing a plan",
    "implement": "Claude is making the change",
    "validate": "Running the tests in the sandbox",
    "review": "A second Claude session is reviewing the change",
    "repair": "Claude is fixing problems",
    "policy": "Checking which files were changed",
    "finish": "Saving the result",
}


def show(event: EventEnvelope) -> None:
    data = event.payload
    if event.type == "step":
        print(f"\n> {STEPS.get(data['node'], data['node'])}")
    elif event.type == "agent.tool_use" and data["name"] != "StructuredOutput":
        print(f"    {data['name']} {Path(data['path']).name if data.get('path') else ''}")
    elif event.type == "validation":
        print(f"    tests {'passed' if data['passed'] else 'FAILED'}")
    elif event.type == "review":
        print(f"    {len(data['findings'])} review finding(s)")
        for finding in data["findings"]:
            print(f"    - {finding['severity']}: {finding['explanation']}")


def demo_repository(destination: Path) -> Path:
    shutil.copytree(ROOT / "examples" / "practice-project", destination)
    identity = ["-c", "user.name=demo", "-c", "user.email=demo@example.invalid"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *identity, *args], cwd=destination, check=True)
    return destination


def ask(runner: ImplementationRunner, result: Result) -> Result:
    while result.outcome == "awaiting_approval" and result.approval:
        approval = result.approval
        if approval["kind"] == "plan":
            print(f"\n----- PLAN -----\n{approval['plan']}\n----------------")
        else:
            print("\nSensitive changes need your approval:")
            print("\n".join(f"  - {reason}" for reason in approval["reasons"]))
            print(f"See the files in {runner.home / 'runs' / result.run_id / 'workspace'}")
        answer = input("approve, reject, or revise <what to change>: ").strip()
        decision, _, comment = answer.partition(" ")
        if decision not in ("approve", "reject", "revise"):
            print("Please type approve, reject, or revise followed by your comment.")
            continue
        result = runner.decide(result.run_id, decision, approval["hash"], comment)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task", nargs="?", help="what to do, in plain words")
    parser.add_argument("--repo", type=Path, help="a local git repository with autopilot.yaml")
    parser.add_argument("--demo", action="store_true", help="use the practice project")
    parser.add_argument("--resume", metavar="RUN_ID", help="continue an earlier run")
    parser.add_argument("--model", help="Claude model, for example haiku")
    parser.add_argument("--home", type=Path, default=Path.home() / ".autopilot")
    args = parser.parse_args()
    if not (args.resume or args.demo or (args.repo and args.task)):
        parser.error("use --demo, or --repo with a task, or --resume")

    runner = ImplementationRunner(
        args.home, {"claude": ClaudeCodeProvider(model=args.model)}, on_event=show
    )
    run_id = args.resume or datetime.now().strftime("run-%Y%m%d-%H%M%S")
    print(f"Run {run_id}")
    try:
        if args.resume:
            result = runner.resume(run_id)
        else:
            repo = (
                demo_repository(args.home.resolve() / "demo" / run_id) if args.demo else args.repo
            )
            task = args.task or DEMO_TASK
            print(f"Task: {task}")
            result = runner.start(run_id, str(repo.resolve()), task)
        result = ask(runner, result)
    except (KeyboardInterrupt, EOFError):
        print(f"\nStopped. Continue with: --resume {run_id}")
        return 6
    except WorkspaceError as exc:
        print(f"Cannot run: {exc}")
        return 1

    print(f"\n=== {result.outcome.replace('_', ' ').upper()} ===")
    if result.detail:
        print(result.detail)
    if result.outcome == "ready_to_publish" and result.artifacts:
        patch = result.artifacts / "change.patch"
        print(f"\n{patch.read_text()}")
        print(f"Patch saved to {patch}. Your repository was not modified.")
        return 0
    return 6 if result.outcome in ("needs_clarification", "parked") else 1


if __name__ == "__main__":
    sys.exit(main())
