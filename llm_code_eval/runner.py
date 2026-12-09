"""Runs every test case of a task against each candidate, one process per test."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .static_check import Finding, check_source, count, has_blocking_error
from .task import Task, TestCase

HARNESS = Path(__file__).with_name("_harness.py")


@dataclass
class TestResult:
    index: int
    case: TestCase
    status: str  # passed | failed | error | timeout | skipped
    actual: Any = None
    error: str | None = None
    seconds: float | None = None


@dataclass
class CandidateResult:
    name: str
    path: Path
    findings: list[Finding]
    tests: list[TestResult] = field(default_factory=list)

    def tally(self, status: str) -> int:
        return sum(1 for t in self.tests if t.status == status)

    @property
    def passed(self) -> int:
        return self.tally("passed")

    @property
    def total(self) -> int:
        return len(self.tests)

    @property
    def high_risk(self) -> int:
        return count(self.findings, "high")

    @property
    def total_seconds(self) -> float:
        return sum(t.seconds or 0.0 for t in self.tests)

    @property
    def all_passed(self) -> bool:
        return self.total > 0 and self.passed == self.total


def find_candidates(directory: Path) -> list[Path]:
    files = sorted(p for p in directory.glob("*.py") if not p.name.startswith("_"))
    if not files:
        raise FileNotFoundError(f"no candidate .py files in {directory}")
    return files


def evaluate(task: Task, candidates: list[Path], timeout_s: float | None = None) -> list[CandidateResult]:
    timeout = timeout_s or task.timeout_s
    return [_evaluate_one(task, path, timeout) for path in candidates]


def _evaluate_one(task: Task, path: Path, timeout: float) -> CandidateResult:
    source = path.read_text(encoding="utf-8", errors="replace")
    result = CandidateResult(name=path.stem, path=path, findings=check_source(source, task.entrypoint))

    if has_blocking_error(result.findings):
        reason = "; ".join(f.message for f in result.findings if f.severity == "error")
        result.tests = [TestResult(i, c, "skipped", error=reason) for i, c in enumerate(task.tests, 1)]
        return result

    with tempfile.TemporaryDirectory(prefix="llm-code-eval-") as tmp:
        workdir = Path(tmp)
        load_error: str | None = None
        for index, case in enumerate(task.tests, start=1):
            if load_error:
                result.tests.append(TestResult(index, case, "skipped", error=load_error))
                continue
            raw = _run_case(path.resolve(), task.entrypoint, case, timeout, workdir)
            test = _judge(index, case, raw)
            if raw.get("phase") == "load" and not raw.get("ok", True):
                load_error = test.error
            result.tests.append(test)
    return result


def _run_case(candidate: Path, entrypoint: str, case: TestCase, timeout: float, workdir: Path) -> dict:
    case_file = workdir / "case.json"
    out_file = workdir / "result.json"
    out_file.unlink(missing_ok=True)
    case_file.write_text(json.dumps({"args": case.args, "kwargs": case.kwargs}), encoding="utf-8")
    cmd = [sys.executable, "-I", str(HARNESS), str(candidate), entrypoint, str(case_file), str(out_file)]
    try:
        proc = subprocess.run(
            cmd, cwd=workdir, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"timeout": True}
    if not out_file.exists():
        tail = (proc.stderr or "").strip()[-300:]
        return {"phase": "process", "ok": False, "exception": "ProcessExit",
                "message": f"exit code {proc.returncode} without a result" + (f": {tail}" if tail else "")}
    return json.loads(out_file.read_text(encoding="utf-8"))


def _judge(index: int, case: TestCase, raw: dict) -> TestResult:
    if raw.get("timeout"):
        return TestResult(index, case, "timeout", error="time limit exceeded")
    seconds = raw.get("seconds")
    if not raw.get("ok"):
        exc = raw.get("exception", "Error")
        message = f"{exc}: {raw.get('message', '')}".rstrip(": ")
        if case.raises and raw.get("phase") == "call" and exc == case.raises:
            return TestResult(index, case, "passed", actual=f"raised {exc}", seconds=seconds)
        status = "failed" if case.raises and raw.get("phase") == "call" else "error"
        return TestResult(index, case, status, actual=f"raised {exc}", error=message, seconds=seconds)
    value = raw.get("value")
    if case.raises:
        return TestResult(index, case, "failed", actual=value, seconds=seconds)
    status = "passed" if value == case.expected else "failed"
    return TestResult(index, case, status, actual=value, seconds=seconds)
