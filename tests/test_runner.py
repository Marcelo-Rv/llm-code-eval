import tempfile
import unittest
from pathlib import Path

from llm_code_eval.report import rank, rationale, to_json, to_markdown
from llm_code_eval.runner import evaluate, find_candidates
from llm_code_eval.task import Task, TestCase, load_task

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "is_valid_ipv4"


def make_task(tests, timeout=5.0):
    return Task(id="t", prompt="", entrypoint="f", tests=tests, timeout_s=timeout)


def write(directory: Path, name: str, source: str) -> Path:
    path = directory / name
    path.write_text(source, encoding="utf-8")
    return path


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_one(self, source, tests, timeout=5.0):
        path = write(self.dir, "cand.py", source)
        return evaluate(make_task(tests, timeout), [path])[0]

    def statuses(self, result):
        return [t.status for t in result.tests]

    def test_pass_and_fail(self):
        result = self.run_one(
            "def f(x):\n    return x * 2\n",
            [TestCase(args=[2], kwargs={}, expected=4), TestCase(args=[3], kwargs={}, expected=7)],
        )
        self.assertEqual(self.statuses(result), ["passed", "failed"])
        self.assertEqual(result.tests[1].actual, 6)

    def test_tuple_result_matches_json_list(self):
        result = self.run_one("def f():\n    return (1, 2)\n", [TestCase(args=[], kwargs={}, expected=[1, 2])])
        self.assertEqual(self.statuses(result), ["passed"])

    def test_expected_exception(self):
        source = "def f(x):\n    if x < 0:\n        raise ValueError('negative')\n    return x\n"
        result = self.run_one(source, [
            TestCase(args=[-1], kwargs={}, raises="ValueError"),
            TestCase(args=[1], kwargs={}, raises="ValueError"),
            TestCase(args=[-1], kwargs={}, raises="TypeError"),
        ])
        self.assertEqual(self.statuses(result), ["passed", "failed", "failed"])

    def test_unexpected_exception_is_error(self):
        result = self.run_one("def f():\n    return 1 / 0\n", [TestCase(args=[], kwargs={}, expected=1)])
        self.assertEqual(self.statuses(result), ["error"])
        self.assertIn("ZeroDivisionError", result.tests[0].error)

    def test_infinite_loop_times_out(self):
        result = self.run_one("def f():\n    while True:\n        pass\n", [TestCase(args=[], kwargs={}, expected=1)], timeout=1.0)
        self.assertEqual(self.statuses(result), ["timeout"])

    def test_sys_exit_does_not_crash_the_runner(self):
        result = self.run_one("import sys\ndef f():\n    sys.exit(3)\n", [TestCase(args=[], kwargs={}, expected=1)])
        self.assertEqual(self.statuses(result), ["error"])

    def test_load_failure_skips_remaining_tests(self):
        source = "raise RuntimeError('broken at import')\ndef f():\n    return 1\n"
        result = self.run_one(source, [TestCase(args=[], kwargs={}, expected=1)] * 3)
        self.assertEqual(self.statuses(result), ["error", "skipped", "skipped"])

    def test_syntax_error_skips_execution(self):
        result = self.run_one("def f(:\n", [TestCase(args=[], kwargs={}, expected=1)])
        self.assertEqual(self.statuses(result), ["skipped"])

    def test_printing_does_not_corrupt_result(self):
        result = self.run_one("def f():\n    print('noise')\n    return 5\n", [TestCase(args=[], kwargs={}, expected=5)])
        self.assertEqual(self.statuses(result), ["passed"])


class ExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task = load_task(EXAMPLE)
        cls.results = {r.name: r for r in evaluate(cls.task, find_candidates(cls.task.candidates_dir))}

    def test_expected_scores(self):
        scores = {name: r.passed for name, r in self.results.items()}
        self.assertEqual(scores, {"candidate_a": 16, "candidate_b": 14, "candidate_c": 12})

    def test_ranking_and_risk(self):
        ranked = [r.name for r in rank(list(self.results.values()))]
        self.assertEqual(ranked, ["candidate_a", "candidate_b", "candidate_c"])
        self.assertEqual(self.results["candidate_c"].high_risk, 1)

    def test_rationale_names_the_bugs(self):
        text = " ".join(rationale(list(self.results.values())))
        self.assertIn("Preferred: candidate_a.", text)
        self.assertIn("leading zero", text)
        self.assertIn("eval()", text)

    def test_reports_render(self):
        results = list(self.results.values())
        self.assertIn("| 1 | candidate_a | 16/16 |", to_markdown(self.task, results))
        self.assertIn('"ranking"', to_json(self.task, results))


if __name__ == "__main__":
    unittest.main()
