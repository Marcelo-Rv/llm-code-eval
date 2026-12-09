"""Command-line interface: `python -m llm_code_eval run|check ...`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .report import rank, rationale, to_json, to_markdown
from .runner import evaluate, find_candidates
from .static_check import check_source
from .task import TaskError, load_task


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        prog="llm-code-eval",
        description="Compare AI-generated code solutions with tests and a static safety check.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a task's tests against candidate solutions")
    run.add_argument("task", help="task directory (with task.json) or path to task.json")
    run.add_argument("--candidates", help="directory with candidate .py files (default: <task>/candidates)")
    run.add_argument("--md", help="write the full Markdown report to this file")
    run.add_argument("--json", dest="json_out", help="write the JSON report to this file")
    run.add_argument("--timeout", type=float, help="override the per-test timeout, in seconds")

    check = sub.add_parser("check", help="static safety check of Python files, without running them")
    check.add_argument("files", nargs="+", help="Python files to check")
    check.add_argument("--entrypoint", help="function that must be defined in each file")

    args = parser.parse_args(argv)
    try:
        return _run(args) if args.command == "run" else _check(args)
    except (TaskError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _run(args: argparse.Namespace) -> int:
    task = load_task(args.task)
    directory = Path(args.candidates) if args.candidates else task.candidates_dir
    results = evaluate(task, find_candidates(directory), timeout_s=args.timeout)

    print(f"Task: {task.id} ({len(task.tests)} tests)\n")
    width = max(len(r.name) for r in results)
    for pos, r in enumerate(rank(results), start=1):
        risk = f"  high-risk findings: {r.high_risk}" if r.high_risk else ""
        print(f"{pos}. {r.name:<{width}}  {r.passed:>3}/{r.total} passed{risk}")
    print("\nSuggested rationale:")
    for line in rationale(results):
        print(f"- {line}")

    if args.md:
        Path(args.md).write_text(to_markdown(task, results) + "\n", encoding="utf-8")
        print(f"\nMarkdown report: {args.md}")
    if args.json_out:
        Path(args.json_out).write_text(to_json(task, results) + "\n", encoding="utf-8")
        print(f"JSON report: {args.json_out}")

    return 0 if any(r.all_passed for r in results) else 1


def _check(args: argparse.Namespace) -> int:
    worst = 0
    for name in args.files:
        path = Path(name)
        if not path.is_file():
            raise FileNotFoundError(f"file not found: {path}")
        findings = check_source(path.read_text(encoding="utf-8", errors="replace"), args.entrypoint)
        print(f"{path}: {len(findings)} finding(s)")
        for f in findings:
            print(f"  {f}")
        if any(f.severity in ("error", "high") for f in findings):
            worst = 1
    return worst


if __name__ == "__main__":
    sys.exit(main())
