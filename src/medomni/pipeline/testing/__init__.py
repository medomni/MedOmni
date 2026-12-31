"""The testing kit: the checks MedOmni's CI runs, for plug-in packages to run in their own CI.

Projects and plug-in packages register checks in the `medomni.checks` entry-point group. A check is a callable
that takes no arguments and raises on failure. MedOmni registers three, over every installed plug-in package:
`contracts` (here), `datasets` (Studio) and `encoders` (Perception). `medomni plugins --check` runs them all.
"""
from __future__ import annotations

from pathlib import Path as _Path

# Dummy dataset packages, one per dataset shape (part 5): dummy-mimic, dummy-omop, dummy-bdsp
DATASETS = _Path(__file__).resolve().parent / "datasets"

from dataclasses import dataclass

from medomni.pipeline import plugins


@dataclass(frozen=True)
class CheckResult:
    name: str  # <package>:<name>
    ok: bool
    message: str = ""


def checks() -> plugins.Resolved:
    return plugins.resolve(plugins.CHECKS)


class CheckFailed(AssertionError):
    """A check's problems, one per line."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))


def plugin_contracts() -> None:
    """Every plug-in content folder is found, its files follow their contracts, and no name clashes."""
    from medomni.pipeline.contracts.check import results

    roots, bad = plugins.roots(plugins.home())
    problems = [f.error for f in bad]
    problems += [f"{r.package}: {r.error}" for r in results([r for r in roots if r[0] != plugins.BUILTIN]) if r.error is not None]
    problems += [f"{p.full_name}: {msg}" for r in plugins.content(roots).values() for p, msg in r.errors]
    if problems:
        raise CheckFailed(problems)


def plugin_content(kind: str) -> list[plugins.Content]:
    """The content pieces of one kind that installed plug-in packages add."""
    found = plugins.content(plugins.roots(plugins.home())[0]).get(kind)
    return [p for p in found.pieces.values() if not p.builtin] if found else []


def run_checks(names: list[str] | None = None) -> list[CheckResult]:
    """Run every registered check, or only those named (short or full names)."""
    r = checks()
    results = [CheckResult(p.full_name, False, msg) for p, msg in r.errors]
    for name, piece in sorted(r.pieces.items()):
        if names and name not in names and piece.full_name not in names:
            continue
        try:
            piece.load()()
            results.append(CheckResult(piece.full_name, True))
        except Exception as e:  # a failing check is a result, not a crash
            results.append(CheckResult(piece.full_name, False, str(e) if isinstance(e, CheckFailed) else f"{type(e).__name__}: {e}"))
    return results
