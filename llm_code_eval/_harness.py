"""Runs one test case against one candidate file, in its own process. Internal module.

Usage (called by runner.py):
    python -I _harness.py <candidate.py> <entrypoint> <case.json> <result.json>

The result is written to <result.json> instead of stdout, so anything the candidate
prints cannot corrupt it.
"""

import importlib.util
import json
import sys
import time
import traceback


def _failure(phase, exc):
    return {
        "phase": phase,
        "ok": False,
        "exception": type(exc).__name__,
        "message": str(exc),
        "traceback": traceback.format_exc(limit=5),
    }


def main(argv):
    candidate, entrypoint, case_path, out_path = argv[1:5]
    with open(case_path, encoding="utf-8") as f:
        case = json.load(f)

    try:
        spec = importlib.util.spec_from_file_location("candidate", candidate)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        func = getattr(module, entrypoint)
    except BaseException as exc:  # noqa: BLE001 - report everything, including SystemExit
        result = _failure("load", exc)
    else:
        start = time.perf_counter()
        try:
            value = func(*case.get("args", []), **case.get("kwargs", {}))
        except BaseException as exc:  # noqa: BLE001
            result = _failure("call", exc)
        else:
            result = {"phase": "call", "ok": True, "value": value}
        result["seconds"] = time.perf_counter() - start

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, default=repr, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
