import unittest

from llm_code_eval.static_check import check_source


def severities(findings):
    return [f.severity for f in findings]


class StaticCheckTests(unittest.TestCase):
    def test_clean_code_has_no_findings(self):
        self.assertEqual(check_source("def f(x):\n    return x + 1\n", "f"), [])

    def test_eval_is_high_risk(self):
        findings = check_source("def f(s):\n    return eval(s)\n", "f")
        self.assertEqual(severities(findings), ["high"])
        self.assertEqual(findings[0].line, 2)

    def test_os_system_flags_module_and_call(self):
        findings = check_source("import os\ndef f():\n    os.system('ls')\n", "f")
        self.assertIn("high", severities(findings))
        self.assertIn("medium", severities(findings))

    def test_from_import_of_dangerous_function(self):
        findings = check_source("from shutil import rmtree\ndef f():\n    pass\n", "f")
        self.assertIn("high", severities(findings))

    def test_subprocess_import_is_high_risk(self):
        findings = check_source("import subprocess\ndef f():\n    pass\n")
        self.assertEqual(severities(findings), ["high"])

    def test_syntax_error_is_reported(self):
        findings = check_source("def f(:\n    pass\n", "f")
        self.assertEqual(severities(findings), ["error"])
        self.assertIn("SyntaxError", findings[0].message)

    def test_missing_entrypoint_is_error(self):
        findings = check_source("def other():\n    pass\n", "f")
        self.assertEqual(severities(findings), ["error"])

    def test_entrypoint_may_be_an_assignment(self):
        self.assertEqual(check_source("f = lambda x: x\n", "f"), [])


if __name__ == "__main__":
    unittest.main()
