"""Keeps the Core protected. It runs on every pull request, and stops the merge if either rule is broken.

    python release/core_check.py <the changed files>

The owner's approval is GitHub's job: .github/CODEOWNERS has one line, `/src/medomni/core/ @<owner>`, and the branch
asks for a review by the code owner.
"""
import ast
import sys
from pathlib import Path

CORE = "src/medomni/core/"
WITH_IT = (CORE, "tests/core/", "docs/")  # its tests and its explanation change together with it
MAY_IMPORT = sys.stdlib_module_names | {"pydantic"}


def mixed(changed: list[str]) -> list[str]:
    """Files that may not be in the same change as the Core."""
    return [f for f in changed if not f.startswith(WITH_IT)] if any(f.startswith(CORE) for f in changed) else []


def outside(core: Path) -> list[str]:
    """Imports in the Core of anything but Python, pydantic and the Core."""
    out = []
    for file in sorted(core.rglob("*.py")):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            out += [f"{file.relative_to(core)} imports {n}" for n in names
                    if n.split(".")[0] not in MAY_IMPORT and n != "medomni.core" and not n.startswith("medomni.core.")]
    return out


if __name__ == "__main__":
    problems = [f"{f} must be a change of its own, apart from the Core" for f in mixed(sys.argv[1:])] + outside(Path(CORE))
    print("\n".join(problems))
    sys.exit(bool(problems))
