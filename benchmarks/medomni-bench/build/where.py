"""Where a dataset's questions are: its labels, its evidence rules, and its task templates with their cohorts.

A dataset package may hold them itself, as every package did in 0.3; yours and a plug-in's may still do so. The four
datasets of MedOmni-Bench hold only how to read the data, and their questions are in this benchmark's folder:

    benchmarks/medomni-bench/questions/<dataset>/labels.yaml, evidence.yaml, tasks/<template>/

A task template that somebody added to one of those four packages is found too, and so is one that a plug-in package
adds to a dataset it doesn't hold itself, in its own `datasets/<dataset>/tasks/<template>/`.
"""
from __future__ import annotations

from pathlib import Path

from medomni.pipeline import places, plugins

QUESTIONS = "benchmarks/medomni-bench/questions"


def rules(package: Path) -> Path:
    """The folder with a package's labels.yaml and evidence.yaml: the package, or its folder in MedOmni-Bench."""
    package = Path(package)
    ours = places.root_of(package) / QUESTIONS / package.name
    return ours if not (package / "labels.yaml").is_file() and ours.is_dir() else package


def homes(package: Path) -> list[Path]:
    """Every folder with a `tasks/` for this package: its own first, then those of plug-ins that add tasks to it."""
    package = Path(package)
    added = [places.at(f.path, f"datasets/{package.name}") for f in plugins.folders() if f.path]
    return list(dict.fromkeys([rules(package), package, *(d for d in added if not (d / "dataset.yaml").is_file())]))


def templates(package: Path) -> list[Path]:
    """The folder of every task template of a package, by name."""
    return sorted((d for home in homes(package) for d in (home / "tasks").glob("*/")), key=lambda d: d.name)


def template(package: Path, template_id: str) -> Path:
    """The folder of one task template. Where a new one goes, when there is none of that name."""
    return next((d for d in templates(package) if d.name == template_id), rules(package) / "tasks" / template_id)


def name(package: Path, path: Path) -> str:
    """A file's path inside its dataset package, as 0.3 had it: the same wherever the file is now."""
    home = next(h for h in homes(package) if path.is_relative_to(h))
    return path.relative_to(home).as_posix()
