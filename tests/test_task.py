import json
import tempfile
import unittest
from pathlib import Path

from llm_code_eval.task import TaskError, load_task

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "is_valid_ipv4"


def write_task(directory: Path, data) -> Path:
    path = directory / "task.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TaskTests(unittest.TestCase):
    def test_loads_bundled_example(self):
        task = load_task(EXAMPLE)
        self.assertEqual(task.entrypoint, "is_valid_ipv4")
        self.assertEqual(len(task.tests), 16)
        self.assertEqual(task.candidates_dir, EXAMPLE / "candidates")

    def test_rejects_expected_and_raises_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_task(Path(tmp), {"entrypoint": "f", "tests": [{"args": [], "expected": 1, "raises": "ValueError"}]})
            with self.assertRaises(TaskError):
                load_task(path)

    def test_rejects_invalid_entrypoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_task(Path(tmp), {"entrypoint": "not a name", "tests": [{"expected": 1}]})
            with self.assertRaises(TaskError):
                load_task(path)

    def test_rejects_empty_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_task(Path(tmp), {"entrypoint": "f", "tests": []})
            with self.assertRaises(TaskError):
                load_task(path)

    def test_missing_file(self):
        with self.assertRaises(TaskError):
            load_task(Path("does-not-exist") / "task.json")


if __name__ == "__main__":
    unittest.main()
