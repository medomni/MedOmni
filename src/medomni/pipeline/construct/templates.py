"""A builder for benchmarks that ask a few questions about many cases. All 18 converted benchmarks work this way.

    templates/<name>/   a Harbor task folder with {{blanks}} in instruction.md and task.toml
    templates/common/   optional: files that all templates share
    a Case              one filling of one template

The question is open and a doctor can review it once. The cases come from the data, so they exist only on your machine.
"""
from __future__ import annotations

import re
import shutil
from abc import abstractmethod
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from medomni.core.protocol import BuiltTask, TaskBuilder

BLANK = re.compile(r"\{\{([a-z0-9_.-]+)\}\}")
WITH_BLANKS = ("instruction.md", "task.toml")
FOLDERS = ("environment", "tests", "solution")
Files = dict[str, str | Path]  # a path in the task folder -> its text, or a file or folder to copy


class Case(NamedTuple):
    template: str
    id: str  # our own id, never a patient's or a hospital's. The task is named <template>-<id>
    values: dict[str, str] = {}  # blank -> text. Exactly the blanks of the template
    shown: Files = {}  # files for the agent, in environment/
    hidden: Files = {}  # files that the agent must never see, in tests/ and solution/
    about: dict[str, Any] = {}  # what the score must know
    until: datetime | None = None  # for a case that predicts: the moment of the prediction


class TemplateBuilder(TaskBuilder):
    """Write `cases()`, and this builder does the rest.

        class Questions(TemplateBuilder):
            name, version = "toy", "1"

            def cases(self):
                for row in read(self.data / "toy/questions.jsonl"):
                    yield Case("question", row["id"], {"question": row["text"]}, hidden={"tests/answer.txt": row["answer"]})
    """

    @abstractmethod
    def cases(self) -> Iterable[Case]:
        """Every case of the set, in a fixed order."""

    def shared(self) -> Files:
        """Optional. Large read-only data that many tasks use, by name. Tasks mount it from ../../../shared/<name>."""
        return {}

    def build(self, out: Path) -> Iterable[BuiltTask]:
        templates = {}
        for c in self.cases():
            name = f"{c.template}-{c.id}"
            if c.template not in templates:
                templates[c.template] = _Template(self.recipe / "templates", c.template, self.judge)
            _only(c.shown, "environment", "shown", name)
            _only(c.hidden, ("tests", "solution"), "hidden", name)
            templates[c.template].fill(name, c, out / "tasks" / name)
            yield BuiltTask(name=name, about={"template": c.template, **c.about}, answers=tuple(sorted(c.hidden)), until=c.until)
        for name, x in self.shared().items():
            _put(x, out / "shared" / name)


class _Template:
    """One question: the common files, with this template's own on top."""

    def __init__(self, folder: Path, name: str, judge: str):
        if not (folder / name).is_dir() or name == "common":
            raise ValueError(f"no template '{name}' in templates/")
        self.layers = [p for p in (folder / "common", folder / name) if p.is_dir()]
        self.text = {f: self._include(self._read(f)).replace("{{judge_host}}", judge or "{{judge_host}}") for f in WITH_BLANKS}
        self.blanks = {b for t in self.text.values() for b in BLANK.findall(t)}

    def _read(self, name: str) -> str:
        return next(p / name for p in reversed(self.layers) if (p / name).is_file()).read_text(encoding="utf-8")

    def _include(self, text: str) -> str:
        """{{file.md}} is another file of the template, such as a text that several questions share."""
        return BLANK.sub(lambda m: self._read(m[1]).removesuffix("\n") if "." in m[1] else m[0], text)

    def fill(self, name: str, case: Case, out: Path) -> None:
        if set(case.values) != self.blanks:
            raise ValueError(f"{name}: the template's blanks are {sorted(self.blanks)}, the case fills {sorted(case.values)}")
        out.mkdir(parents=True)  # fails if two cases have the same name
        for layer in self.layers:
            for folder in FOLDERS:
                if (layer / folder).is_dir():
                    shutil.copytree(layer / folder, out / folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        for f, text in self.text.items():
            (out / f).write_text(BLANK.sub(lambda m: case.values[m[1]], text), encoding="utf-8")
        for f, x in {**case.shown, **case.hidden}.items():
            if (out / f).exists():
                raise ValueError(f"{name}: {f} is already in the template")
            _put(x, out / f)


def _only(files: Files, sides: str | tuple[str, ...], what: str, name: str) -> None:
    for f in files:
        if Path(f).parts[0] not in (sides if isinstance(sides, tuple) else (sides,)) or ".." in Path(f).parts:
            raise ValueError(f"{name}: {f} may not be in `{what}`")


def _put(x: str | Path, to: Path) -> None:
    to.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(x, str):
        to.write_bytes(x.encode())
    elif x.is_dir():
        shutil.copytree(x, to)
    else:
        shutil.copyfile(x, to)
