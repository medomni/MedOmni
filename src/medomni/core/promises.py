"""The two promises of a recipe, the eight rules that keep them, and the fingerprint.

    recipe + licensed data = the complete tasks        (core/protocol.py says what a recipe is)

    Privacy   no licensed data leaves your machine
    Parity    recipe + data gives the same tasks in every lab

The Core says what is promised. It does not look: how a rule is checked changes with every new kind of data, file and
container, so the checks live in the Pipeline (pipeline/checks), where a better one can replace an old one without a
change here. A check fills a rule's slot: it gets facts about a finished task set and gives a list of problems. An
empty list is a pass, and anything else stops the build. There is no warning: a check that can't look stops.

Whether a task is set correctly is no promise of MedOmni: an answer in sight, a date from the future, an unfair score.
That is its authors' business, as the questions and the score are.

Licensed tasks can't be shared, so nobody can look at another lab's tasks. But a fingerprint can be shared. It has two
hashes, because they answer two questions:

    recipe   the same recipe?   over every file of the recipe, the builder, and the versions of the data
    tasks    the same tasks?    over the finished tasks

The first says what somebody meant to build. It can't see that a copy of the data was changed or incomplete, and the
second can. When both agree, the scores compare.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from medomni.core import Contract, NonEmpty, Sha256, Slug, Version

#: Privacy. The sentence beside each name is the fact that its check decides.
NO_DATA = "No data in the recipe"  # every file of a recipe is text, and none holds a patient's id of your copy
ONLY_NAMED = "Only named data"  # a task set names its data, and its builder is handed that data and no other
PUBLIC = '"Public" needs proof'  # data is licensed, unless its policy says open or MedOmni fetched it itself
PLACES = "The licence's places"  # a model reads licensed data only where the policy allows, and no name is an id
CLOSED = "Closed network"  # with licensed data, a task reaches the allowed models and nothing else
PRIVACY = (NO_DATA, ONLY_NAMED, PUBLIC, PLACES, CLOSED)

#: Parity
RIGHT_DATA = "The right data"  # your copy is the version that the card names
ALL_TASKS = "All tasks"  # the count is the card's count, no task is twice, and every arm holds the same cases
SAME_TASKS = "The same tasks"  # the recipe gives one hash, however often and wherever it is built
PARITY = (RIGHT_DATA, ALL_TASKS, SAME_TASKS)

#: The eight rules by name. A build and a report file every problem under one of them.
RULES = (*PRIVACY, *PARITY)

#: The slot of a rule: a check gets what it needs to look at and gives its problems. No problem is a pass.
Check = Callable[..., list[str]]


class Fingerprint(Contract):
    """What one built task set is. It is kept beside the tasks and repeated in every score."""

    benchmark: Slug
    set: Slug
    version: Version  # of the benchmark's folder
    builder: NonEmpty  # "<name>/<version>"
    data: dict[Slug, NonEmpty] = {}  # dataset -> the exact version used
    medomni: NonEmpty
    tasks: int
    recipe: NonEmpty  # the hash of the recipe, with its method in front: "rcp1:..."
    sha256: Sha256  # over all tasks, and the large files that they share


def recipe_hash(folder: Path, builder: str, data: Mapping[str, str]) -> str:
    """The hash of a recipe: every file of the benchmark's folder, the builder's name and version, and the versions
    of the data. Two labs with the same hash built from the same recipe.

    It is the whole folder, and no builder chooses which files count. A builder that could leave its question out of
    the hash could change the question without anybody noticing. The name of the method is in front, so that a later
    method can be told apart. MedOmni 0.3 had another one ("cfg1:"), over a list of config files.
    """
    files = sorted(f for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc")
    h = hashlib.sha256(f"builder\0{builder}\0data\0{json.dumps(dict(data), sort_keys=True)}\0".encode())
    for f in files:
        h.update(f"{f.relative_to(folder).as_posix()}\0{f.stat().st_size}\0".encode() + f.read_bytes())
    return "rcp1:" + h.hexdigest()


def of(folders: Iterable[Path], tasks: Iterable[Any] = ()) -> str:
    """One hash over a built set: every file's path, size and bytes, in a fixed order, and what each task carries for
    the score (`about`, its arm and its moment of prediction). Dates and permissions of files don't count.

    Why the tasks too: `about` is never written into a folder, and the scorer reads it. Two sets with the same files
    and another `about` would give other scores under the same hash. Links are refused. A link says where a file is on
    this machine, not what is in it.
    """
    h = hashlib.sha256()
    for n, folder in enumerate(folders):
        for f in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
            if f.is_symlink():
                raise ValueError(f"{f.relative_to(folder).as_posix()} is a link; a built task set holds its own files")
            if f.is_file():
                h.update(f"{n}\0{f.relative_to(folder).as_posix()}\0{f.stat().st_size}\0".encode())
                with open(f, "rb") as file:
                    while block := file.read(1 << 22):
                        h.update(block)
    facts = ([t.arm, t.name, t.about, t.until.isoformat() if t.until else None] for t in tasks)
    for line in sorted(json.dumps(f, sort_keys=True, default=str) for f in facts):
        h.update(b"task\0" + line.encode() + b"\0")
    return h.hexdigest()


def differences(mine: Fingerprint, theirs: Fingerprint) -> list[str]:
    """Why two task sets are not the same, most useful reason first. An empty list means the scores compare.

    Another version of MedOmni is no reason by itself: if the hash is the same, so are the tasks.
    """
    names = ("benchmark", "set", "version", "data", "builder", "recipe", "medomni", "tasks")
    if mine.sha256 == theirs.sha256 and all(getattr(mine, n) == getattr(theirs, n) for n in names[:3]):
        return []
    found = [f"{n}: {getattr(mine, n)} and {getattr(theirs, n)}" for n in names if getattr(mine, n) != getattr(theirs, n)]
    return found or ["the same recipe and data gave other tasks: look for a random choice, a date or a changed copy of the data"]
