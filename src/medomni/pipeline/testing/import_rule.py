"""The import rule: which part may import which.

The Core imports only the Core. The Pipeline's shared code imports the Core and itself, and no stage. Evaluate imports
the Core, the shared code and itself, so a run needs nothing of construct. Construct imports evaluate too, and so does
review, which checks a benchmark's score. A tool imports the Core, the shared code and itself, and no part imports a tool.
No module edits `sys.path`. The check reads source files with the standard library's `ast`; it imports nothing.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

PARTS = ("core", "pipeline", "evaluate", "construct", "review", "tools")
PACKAGES = ("core", "pipeline", "tools", "bench", "perception", "studio")  # the last three are names of 0.3
STAGES = ("evaluate", "construct", "review")  # the folders of the Pipeline that are parts of their own

RULES: dict[str, frozenset[str]] = {
    "core": frozenset({"core"}),
    "pipeline": frozenset({"core", "pipeline"}),
    "evaluate": frozenset({"core", "pipeline", "evaluate"}),
    "construct": frozenset({"core", "pipeline", "evaluate", "construct"}),
    "review": frozenset({"core", "pipeline", "evaluate", "review"}),
    "tools": frozenset({"core", "pipeline", "tools"}),
}


@dataclass(frozen=True)
class Violation:
    path: str  # relative to the package root's parent, e.g. medomni/pipeline/x.py
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.message}"


def _module(rel: Path) -> list[str]:
    parts = list(rel.with_suffix("").parts)
    return parts[:-1] if parts[-1] == "__init__" else parts


def _part(mod: list[str]) -> str | None:
    """`medomni.<part>...` -> part, and `medomni.pipeline.<stage>...` -> stage; the top-level package counts as Core."""
    if not mod or mod[0] != "medomni":
        return None
    if len(mod) == 1:
        return "core"
    if mod[1] == "pipeline" and len(mod) > 2 and mod[2] in STAGES:
        return mod[2]
    return mod[1] if mod[1] in PARTS[:2] + PARTS[-1:] else f"<unknown:{mod[1]}>"


def _edits_sys_path(node: ast.AST) -> bool:
    def is_sys_path(n):
        return isinstance(n, ast.Attribute) and n.attr == "path" and isinstance(n.value, ast.Name) and n.value.id == "sys"

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and is_sys_path(node.func.value):
        return node.func.attr in ("insert", "append", "extend", "remove", "pop", "clear")
    if isinstance(node, (ast.Assign, ast.AugAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return any(is_sys_path(t) or (isinstance(t, ast.Subscript) and is_sys_path(t.value)) for t in targets)
    return False


def check_file(path: Path, root: Path) -> list[Violation]:
    rel = path.relative_to(root)
    mod = _module(rel)
    src = _part(mod)
    shown = str(rel)
    if src is None or src.startswith("<"):
        return [Violation(shown, 1, f"file is outside the parts {PARTS}")]
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package = mod if path.name == "__init__.py" else mod[:-1]
    out = []
    for node in ast.walk(tree):
        targets: list[list[str]] = []
        if isinstance(node, ast.Import):
            targets = [a.name.split(".") for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                up = node.level - 1
                if up >= len(package):
                    out.append(Violation(shown, node.lineno, "relative import climbs out of the medomni package"))
                    continue
                target = package[: len(package) - up] + (node.module.split(".") if node.module else [])
            else:
                target = node.module.split(".")
            # `from medomni import tools` and `from medomni.pipeline import evaluate` import a part, so the name belongs
            # to the target; `from medomni import __version__` takes a name from the top-level package
            named = {1: PACKAGES, 2: STAGES}.get(len(target), ()) if target in (["medomni"], ["medomni", "pipeline"]) else ()
            targets = [target + [a.name] if a.name in named else target for a in node.names]
        elif _edits_sys_path(node):
            out.append(Violation(shown, node.lineno, "edits sys.path"))
        for t in targets:
            dst = _part(t)
            if dst is None:
                continue  # standard library or third party
            if dst not in RULES.get(src, frozenset()):
                out.append(Violation(shown, node.lineno, f"{src} imports {'.'.join(t)} ({dst})"))
    return out


def check_tree(package_dir: Path) -> list[Violation]:
    """Check every .py file under a `medomni` package folder (such as src/medomni)."""
    package_dir = Path(package_dir)
    root = package_dir.parent
    out = []
    for path in sorted(package_dir.rglob("*.py")):
        out += check_file(path, root)
    return out
