# llm-code-eval

Compare AI-generated code solutions objectively: run the same test cases against every candidate, flag risky constructs with a static check, and get a ranking plus a written rationale you can adapt into a review.

Built for the kind of work done in AI training and evaluation (RLHF): given two or more model responses to a coding prompt, decide which one is better **and explain why**, with evidence instead of impressions.

- **Pure Python standard library.** No dependencies. Python 3.10+.
- **Process isolation per test.** Each test case runs in its own interpreter with a timeout, so infinite loops, crashes, `sys.exit()` or noisy `print()` calls cannot break the evaluation.
- **Static safety check** (`ast`-based): flags `eval`/`exec`, process and network modules, file deletion and similar constructs, plus syntax errors and a missing entry point.
- **Reports** in the terminal, Markdown and JSON, including a plain-English rationale that names each failing edge case.

## Quick start

```bash
git clone https://github.com/<your-user>/llm-code-eval.git
cd llm-code-eval
python -m llm_code_eval run examples/is_valid_ipv4 --md report.md
```

Output:

```
Task: is_valid_ipv4 (16 tests)

1. candidate_a   16/16 passed
2. candidate_b   14/16 passed
3. candidate_c   12/16 passed  high-risk findings: 1

Suggested rationale:
- candidate_a passes all 16 tests and has no high-risk findings.
- candidate_b fails 2 of 16 tests: leading zero ('01.2.3.4': expected False, got True); non-ASCII (Arabic-Indic) digits ('١.٢.٣.٤': expected False, got True).
- candidate_c fails 4 of 16 tests: leading whitespace (' 1.2.3.4': expected False, got True); trailing whitespace ('1.2.3.4 ': expected False, got True); plus sign ('+1.2.3.4': expected False, got True); hexadecimal octet ('0x1.2.3.4': expected False, got True). Static check: calls eval(): eval() executes arbitrary code built from its input (line 4).
- Preferred: candidate_a.
```

The full Markdown output for this example is in [`examples/is_valid_ipv4/report.md`](examples/is_valid_ipv4/report.md).

## The example

The task asks for `is_valid_ipv4(address: str) -> bool`. The three candidates were **written by hand to reproduce mistakes that are common in model-generated code**; they are not outputs from any specific model.

| Candidate | What it does | Why it fails |
|---|---|---|
| `candidate_a` | Checks ASCII digits, leading zeros and range | Passes all tests |
| `candidate_b` | Uses `str.isdigit()` and `int()` | `isdigit()` accepts digits from other scripts (`'١'`), and leading zeros slip through |
| `candidate_c` | Turns the string into a list with `eval()` | Accepts whitespace, `+1` and `0x1`; and `eval()` on user input is a code-execution risk |

## Writing your own task

Create a directory with a `task.json` and a `candidates/` folder:

```
my_task/
├── task.json
└── candidates/
    ├── model_x.py
    └── model_y.py
```

`task.json`:

```json
{
  "id": "safe_divide",
  "prompt": "Write safe_divide(a, b) that returns a / b and raises ValueError when b is 0.",
  "entrypoint": "safe_divide",
  "timeout_s": 5,
  "tests": [
    {"args": [6, 3], "expected": 2.0, "note": "exact division"},
    {"args": [1, 0], "raises": "ValueError", "note": "division by zero"},
    {"kwargs": {"a": 5, "b": 2}, "expected": 2.5, "note": "keyword arguments"}
  ]
}
```

| Field | Meaning |
|---|---|
| `entrypoint` | Function each candidate must define |
| `tests[].args` / `kwargs` | Arguments passed to the function |
| `tests[].expected` | Expected return value (compared after JSON conversion, so tuples equal lists) |
| `tests[].raises` | Expected exception class name, instead of `expected` |
| `tests[].note` | Short label for the edge case; used in the rationale |
| `timeout_s` | Per-test time limit, in seconds (default 5) |

Then run:

```bash
python -m llm_code_eval run my_task --md report.md --json report.json
```

## Commands

```bash
python -m llm_code_eval run <task> [--candidates DIR] [--md FILE] [--json FILE] [--timeout SECONDS]
python -m llm_code_eval check <file.py> [<file.py> ...] [--entrypoint NAME]
```

Exit codes: `run` returns 0 when at least one candidate passes every test and 1 otherwise; `check` returns 1 when it finds an error or a high-risk construct; both return 2 for invalid input.

Ranking: more tests passed first; ties are broken by fewer high-risk findings, then by run time.

## Running the tests

```bash
python -m unittest discover -s tests -v
```

## Security note

Process isolation and timeouts protect the evaluation from crashes and hangs, **not your machine from malicious code**: candidates run with your user's permissions. The static check helps you spot risky code before running it, but it is not a sandbox. Run untrusted code inside a container or a disposable virtual machine.

## Project structure

```
llm_code_eval/
├── cli.py           # command-line interface
├── task.py          # task.json loading and validation
├── static_check.py  # ast-based safety and sanity checks
├── runner.py        # runs each test in its own process, judges results
├── _harness.py      # executed inside the child process
└── report.py        # ranking, rationale, Markdown and JSON
```

## License

MIT
