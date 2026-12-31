"""The route check (Bosong, 2026-11-10): before a run, the agent's route against each dataset policy of the set.

Each built task names the datasets its atoms hold data from (`content.json`'s `datasets`). For each, the dataset's
`policy.yaml` gives the route: `deny` refuses the run; `conditional` runs and prints the condition the user must meet;
`allow` runs. A dataset with no policy, or a task that names no dataset, refuses any route but `local`, since its rules
can't be read.
"""
from __future__ import annotations

from pathlib import Path

from medomni.pipeline.contracts import BuiltContent, DatasetPolicy, load
from medomni.pipeline.tasks import layout


def _policy(dataset: str) -> DatasetPolicy | None:
    from medomni.pipeline.loading import find_package

    try:
        p = find_package(dataset) / "policy.yaml"
    except FileNotFoundError:
        return None
    return load(p, DatasetPolicy) if p.is_file() else None


def check_datasets(datasets, route: str) -> tuple[list[str], list[str]]:
    """(problems that refuse the run, conditions to print) for these datasets, each named once."""
    problems, conditions = [], []
    for ds in dict.fromkeys(datasets):
        policy = _policy(ds)
        if policy is None:
            if route != "local":
                problems.append(f"route: {ds} has no policy.yaml, so a {route} route can't be checked")
            continue
        rule = getattr(policy.routes, route)
        if rule == "deny":
            problems.append(f"route: {ds}'s policy denies the {route} route")
        elif rule == "conditional":
            conditions.append(f"{ds}, {route} route: {policy.route_conditions.get(route, 'see its policy.yaml')}")
    return problems, conditions


def check(tree: Path, tasks: list[str], route: str) -> tuple[list[str], list[str]]:
    """The same, for built tasks that name their datasets."""
    unnamed, datasets = [], []
    for task in tasks:
        content = load(layout.content_dir(tree, task) / "content.json", BuiltContent)
        if not content.datasets and route != "local":
            unnamed.append(f"route: {task} names no dataset, so a {route} route can't be checked")
        datasets += content.datasets
    problems, conditions = check_datasets(datasets, route)
    return unnamed + problems, conditions
