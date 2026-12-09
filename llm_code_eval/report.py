"""Ranking, Markdown and JSON reports, and a suggested written rationale."""

from __future__ import annotations

import json
from typing import Any

from .runner import CandidateResult, TestResult
from .task import Task

MAX_VALUE_CHARS = 60


def rank(results: list[CandidateResult]) -> list[CandidateResult]:
    """More tests passed first; ties broken by fewer high-risk findings, then speed."""
    return sorted(results, key=lambda r: (-r.passed, r.high_risk, r.total_seconds, r.name))


def rationale(results: list[CandidateResult]) -> list[str]:
    """Plain-English sentences explaining the ranking, ready to adapt into a review."""
    lines = []
    for r in rank(results):
        problems = [t for t in r.tests if t.status != "passed"]
        if not problems:
            sentence = f"{r.name} passes all {r.total} tests"
        else:
            shown = "; ".join(_explain(t) for t in problems[:4])
            more = f"; and {len(problems) - 4} more" if len(problems) > 4 else ""
            sentence = f"{r.name} fails {len(problems)} of {r.total} tests: {shown}{more}"
        risky = [f for f in r.findings if f.severity in ("high", "error")]
        if risky:
            sentence += ". Static check: " + "; ".join(f"{f.message} (line {f.line})" for f in risky)
        elif not problems:
            sentence += " and has no high-risk findings"
        lines.append(sentence + ".")

    ranked = rank(results)
    best = ranked[0]
    if best.all_passed:
        tied = [r.name for r in ranked if r.all_passed and r.high_risk == best.high_risk]
        if len(tied) > 1:
            lines.append(f"Tie between {', '.join(tied)}: all tests pass; compare readability and edge-case handling by hand.")
        else:
            lines.append(f"Preferred: {best.name}.")
    else:
        lines.append(f"No candidate passes every test; {best.name} is the closest ({best.passed}/{best.total}).")
    return lines


def _explain(t: TestResult) -> str:
    label = t.case.describe()
    if t.status == "timeout":
        return f"{label} (timed out)"
    if t.status in ("error", "skipped"):
        return f"{label} ({t.error})"
    expected = f"raises {t.case.raises}" if t.case.raises else _short(t.case.expected)
    args = ", ".join(_short(a) for a in t.case.args)
    return f"{label} ({args}: expected {expected}, got {_short(t.actual)})"


def _short(value: Any) -> str:
    text = value if isinstance(value, str) and value.startswith("raised ") else repr(value)
    return text if len(text) <= MAX_VALUE_CHARS else text[: MAX_VALUE_CHARS - 3] + "..."


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def to_markdown(task: Task, results: list[CandidateResult]) -> str:
    out = [f"# Evaluation report: {task.id}", ""]
    if task.prompt:
        out += ["## Task", "", task.prompt.strip(), ""]
    out += [
        "## Summary",
        "",
        f"Entry point: `{task.entrypoint}` · {len(task.tests)} tests · timeout {task.timeout_s:g} s per test",
        "",
        "| Rank | Candidate | Passed | Failed | Errors | Timeouts | High-risk findings | Run time (s) |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for pos, r in enumerate(rank(results), start=1):
        errors = r.tally("error") + r.tally("skipped")
        out.append(
            f"| {pos} | {_cell(r.name)} | {r.passed}/{r.total} | {r.tally('failed')} | {errors} | "
            f"{r.tally('timeout')} | {r.high_risk} | {r.total_seconds:.4f} |"
        )
    out += ["", "## Suggested rationale", ""]
    out += [f"- {line}" for line in rationale(results)]
    out += ["", "## Details", ""]
    for r in rank(results):
        out += [f"### {r.name}", ""]
        if r.findings:
            out += ["Static check:", ""]
            out += [f"- **{f.severity}** (line {f.line}): {_cell(f.message)}" for f in r.findings]
            out.append("")
        problems = [t for t in r.tests if t.status != "passed"]
        if not problems:
            out += ["All tests passed.", ""]
            continue
        out += ["| # | Case | Arguments | Expected | Got | Status |", "|---:|---|---|---|---|---|"]
        for t in problems:
            expected = f"raises {t.case.raises}" if t.case.raises else _short(t.case.expected)
            got = t.error if t.status in ("error", "skipped", "timeout") else _short(t.actual)
            args = ", ".join(_short(a) for a in t.case.args)
            out.append(
                f"| {t.index} | {_cell(t.case.note or '')} | {_cell(args)} | {_cell(expected)} | "
                f"{_cell(got)} | {t.status} |"
            )
        out.append("")
    return "\n".join(out)


def to_json(task: Task, results: list[CandidateResult]) -> str:
    payload = {
        "task": {"id": task.id, "entrypoint": task.entrypoint, "tests": len(task.tests), "timeout_s": task.timeout_s},
        "ranking": [r.name for r in rank(results)],
        "rationale": rationale(results),
        "candidates": [
            {
                "name": r.name,
                "file": str(r.path),
                "passed": r.passed,
                "total": r.total,
                "high_risk_findings": r.high_risk,
                "run_time_s": round(r.total_seconds, 6),
                "findings": [{"severity": f.severity, "line": f.line, "message": f.message} for f in r.findings],
                "tests": [
                    {
                        "index": t.index,
                        "note": t.case.note,
                        "args": t.case.args,
                        "kwargs": t.case.kwargs,
                        "expected": t.case.expected,
                        "raises": t.case.raises,
                        "status": t.status,
                        "actual": t.actual,
                        "error": t.error,
                        "seconds": t.seconds,
                    }
                    for t in r.tests
                ],
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False, default=repr)
