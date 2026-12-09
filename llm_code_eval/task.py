"""Loading and validating task definitions (task.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT_S = 5.0


class TaskError(ValueError):
    """Raised when a task definition is missing or invalid."""


@dataclass
class TestCase:
    args: list
    kwargs: dict
    expected: Any = None
    raises: str | None = None
    note: str | None = None

    def describe(self) -> str:
        """Short human-readable label for reports."""
        if self.note:
            return self.note
        parts = [repr(a) for a in self.args] + [f"{k}={v!r}" for k, v in self.kwargs.items()]
        return ", ".join(parts) or "(no arguments)"


@dataclass
class Task:
    id: str
    prompt: str
    entrypoint: str
    tests: list[TestCase]
    timeout_s: float = DEFAULT_TIMEOUT_S
    root: Path = field(default_factory=Path)

    @property
    def candidates_dir(self) -> Path:
        return self.root / "candidates"


def load_task(path: str | Path) -> Task:
    """Load a task from a directory containing task.json, or from the JSON file itself."""
    path = Path(path)
    file = path / "task.json" if path.is_dir() else path
    if not file.is_file():
        raise TaskError(f"task file not found: {file}")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TaskError(f"{file}: invalid JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise TaskError(f"{file}: the top level must be an object")

    entrypoint = data.get("entrypoint")
    if not isinstance(entrypoint, str) or not entrypoint.isidentifier():
        raise TaskError(f"{file}: 'entrypoint' must be a valid Python function name")

    raw_tests = data.get("tests")
    if not isinstance(raw_tests, list) or not raw_tests:
        raise TaskError(f"{file}: 'tests' must be a non-empty list")

    timeout = data.get("timeout_s", DEFAULT_TIMEOUT_S)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise TaskError(f"{file}: 'timeout_s' must be a positive number")

    tests = [_parse_test(file, i, t) for i, t in enumerate(raw_tests, start=1)]
    return Task(
        id=str(data.get("id") or file.parent.name),
        prompt=str(data.get("prompt", "")),
        entrypoint=entrypoint,
        tests=tests,
        timeout_s=float(timeout),
        root=file.parent,
    )


def _parse_test(file: Path, index: int, raw: Any) -> TestCase:
    where = f"{file}: test #{index}"
    if not isinstance(raw, dict):
        raise TaskError(f"{where} must be an object")
    args = raw.get("args", [])
    kwargs = raw.get("kwargs", {})
    if not isinstance(args, list):
        raise TaskError(f"{where}: 'args' must be a list")
    if not isinstance(kwargs, dict):
        raise TaskError(f"{where}: 'kwargs' must be an object")
    has_expected = "expected" in raw
    has_raises = "raises" in raw
    if has_expected == has_raises:
        raise TaskError(f"{where}: give exactly one of 'expected' or 'raises'")
    raises = raw.get("raises")
    if has_raises and (not isinstance(raises, str) or not raises.isidentifier()):
        raise TaskError(f"{where}: 'raises' must be an exception class name, e.g. \"ValueError\"")
    note = raw.get("note")
    return TestCase(
        args=args,
        kwargs=kwargs,
        expected=raw.get("expected"),
        raises=raises,
        note=str(note) if note else None,
    )
