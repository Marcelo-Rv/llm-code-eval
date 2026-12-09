"""Static safety and sanity checks on candidate source code, using the ast module.

This is a reviewer's aid, not a security guarantee: it flags constructs that deserve a
closer look (dynamic code execution, process and network access, file deletion).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

SEVERITY_ORDER = {"error": 0, "high": 1, "medium": 2, "info": 3}

HIGH_RISK_CALLS = {
    "eval": "eval() executes arbitrary code built from its input",
    "exec": "exec() executes arbitrary code",
    "compile": "compile() builds code objects at runtime",
    "__import__": "__import__() loads modules dynamically",
}
HIGH_RISK_MODULES = {
    "subprocess": "can start external processes",
    "socket": "can open network connections",
    "ctypes": "can call native code and bypass Python safety",
    "multiprocessing": "can start new processes",
}
MEDIUM_RISK_MODULES = {
    "os": "gives access to the operating system",
    "shutil": "can copy, move or delete files",
    "pickle": "unpickling untrusted data can execute code",
    "marshal": "loading untrusted data is unsafe",
    "importlib": "loads modules dynamically",
}
HIGH_RISK_ATTRIBUTES = {
    ("os", "system"), ("os", "popen"), ("os", "remove"), ("os", "unlink"),
    ("os", "rmdir"), ("os", "removedirs"), ("os", "kill"), ("os", "fork"),
    ("os", "execv"), ("os", "execve"), ("os", "execl"), ("os", "execvp"),
    ("os", "spawnl"), ("os", "spawnv"), ("os", "startfile"),
    ("shutil", "rmtree"), ("shutil", "move"),
}


@dataclass(frozen=True)
class Finding:
    severity: str  # error | high | medium | info
    line: int
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] line {self.line}: {self.message}"


def check_source(source: str, entrypoint: str | None = None) -> list[Finding]:
    """Return findings for the given source, most severe first."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding("error", exc.lineno or 0, f"SyntaxError: {exc.msg}")]

    visitor = _Visitor()
    visitor.visit(tree)
    findings = visitor.findings

    if entrypoint and not _defines(tree, entrypoint):
        findings.append(Finding("error", 0, f"function '{entrypoint}' is not defined at module level"))

    return sorted(set(findings), key=lambda f: (SEVERITY_ORDER[f.severity], f.line, f.message))


def has_blocking_error(findings: list[Finding]) -> bool:
    return any(f.severity == "error" for f in findings)


def count(findings: list[Finding], severity: str) -> int:
    return sum(1 for f in findings if f.severity == severity)


def _defines(tree: ast.Module, name: str) -> bool:
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return True
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return True
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name) == name for a in node.names):
            return True
    return False


class _Visitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def _flag_module(self, module: str, line: int) -> None:
        root = module.split(".")[0]
        if root in HIGH_RISK_MODULES:
            self.findings.append(Finding("high", line, f"imports '{root}', which {HIGH_RISK_MODULES[root]}"))
        elif root in MEDIUM_RISK_MODULES:
            self.findings.append(Finding("medium", line, f"imports '{root}', which {MEDIUM_RISK_MODULES[root]}"))

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._flag_module(alias.name, node.lineno)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            self._flag_module(node.module, node.lineno)
            root = node.module.split(".")[0]
            for alias in node.names:
                if (root, alias.name) in HIGH_RISK_ATTRIBUTES:
                    self.findings.append(Finding("high", node.lineno, f"imports {root}.{alias.name}()"))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        if isinstance(func, ast.Name):
            if func.id in HIGH_RISK_CALLS:
                self.findings.append(Finding("high", node.lineno, f"calls {func.id}(): {HIGH_RISK_CALLS[func.id]}"))
            elif func.id == "open":
                self.findings.append(Finding("medium", node.lineno, "calls open(): reads or writes files"))
            elif func.id == "input":
                self.findings.append(Finding("info", node.lineno, "calls input(): waits for user input"))
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            if (func.value.id, func.attr) in HIGH_RISK_ATTRIBUTES:
                self.findings.append(Finding("high", node.lineno, f"calls {func.value.id}.{func.attr}()"))
        self.generic_visit(node)
