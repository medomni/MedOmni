"""The checks of parity: a recipe and the data give the same tasks in every lab. Three rules, and each is an exact fact.

    The right data     your copy is the version that the card names
    All tasks          the count is the card's count, no task is twice, and every arm holds the same cases
    The same tasks     the recipe gives one hash, however often and wherever it is built

The Core names these rules and holds the fingerprint (core/promises.py). This file is how MedOmni looks today. Each
check gives a list of problems. An empty list is a pass, and anything else stops the build.

What these checks don't see: a difference that only another machine or another day shows, such as the host's name, the
number of processors or today's date. It shows when two labs compare their fingerprints, which is what a fingerprint
is for. And a case that was lost while another was built twice under two names: the count still fits.
"""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

from medomni.core.promises import ALL_TASKS, RIGHT_DATA, SAME_TASKS
from medomni.core.protocol import BuiltTask

RULES = (RIGHT_DATA, ALL_TASKS, SAME_TASKS)


def right_data(dataset: str, needs: str, have: str | None, get: str = "") -> list[str]:
    """Your copy is exactly the version that the card names. Another version gives other cases under the same names.

    `have` is the version of your copy, by the dataset's package: what the copy states, or, for a release that states
    nothing, the version the package describes. "" is a copy that isn't there or states another thing than a version.
    None means that nobody can tell: no package names a version. That stops too, because a recipe on data of an
    unknown version promises nothing.
    """
    if have is None:
        return [f"{dataset}: nobody can tell the version of your copy: its package names none"]
    if have != needs:
        mine = f"version {have}" if have else "not there, or states no version"
        return [f"{dataset}: the recipe needs version {needs}, and your copy is {mine}. {get}".rstrip()]
    return []


def all_tasks(expected: int, tasks: Sequence[BuiltTask], folders: Iterable[str]) -> list[str]:
    """Every task of the set is there, once. `tasks` is what the builder named, and `folders` every entry that it
    left under tasks/, as "<name>" or "<arm>/<name>".

    The count is the card's, under each arm: a case that is lost on one machine would change the score without
    anybody noticing. No name is twice, every named task has its folder, and no folder is there without a name. An
    arm is the same cases under another condition, so a name stands for one case in every arm.
    """
    if not tasks:
        return ["the builder made no tasks"]
    names, there = Counter(f"{t.arm}/{t.name}" if t.arm else t.name for t in tasks), set(folders)
    twice, missing, extra = sorted(n for n, c in names.items() if c > 1), sorted(set(names) - there), sorted(there - set(names))
    out = [f"{len(twice)} tasks are named twice, such as {twice[0]}"] if twice else []
    out += [f"{len(missing)} tasks were named and have no folder, such as {missing[0]}"] if missing else []
    out += [f"{len(extra)} entries under tasks/ belong to no task that the builder named, such as {extra[0]}"] if extra else []
    arms = Counter(t.arm for t in tasks)
    wrong = [(arm, n) for arm, n in sorted(arms.items(), key=str) if n != expected]
    out += [f"benchmark.toml says {expected} tasks, and {n} were built{' under ' + arm if arm else ''}" for arm, n in wrong]
    cases: dict[str, set[str]] = {}
    for t in tasks:
        cases.setdefault(t.name, set()).add(json.dumps([t.about, t.until], sort_keys=True, default=str))
    other = sorted(n for n, facts in cases.items() if len(facts) > 1) if len(arms) > 1 else []
    return out + ([f"{len(other)} tasks are another case under another arm, such as {other[0]}"] if other else [])


def same_tasks(builds: Mapping[str, str | None]) -> list[str]:
    """With the same data a recipe gives back the same tasks, every time and in every lab.

    `builds` are the hashes of one set that was built several times from the same recipe and data, each under the
    words that say how: "a build in another lab", "a second build with the same cache". The first is the build they
    are compared with. None is a build that gave no tasks.
    """
    (_, first), *others = builds.items()
    return [f"{how} gave other tasks" if sha else f"{how} gave no tasks" for how, sha in others if sha != first]
