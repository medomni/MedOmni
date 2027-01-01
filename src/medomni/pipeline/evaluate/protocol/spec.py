"""The benchmark protocol: the folders and files every benchmark has. It names no benchmark and runs nothing.

    adapters/<benchmark>/       the open recipe      adapter.toml, templates/, cases.py, score.py
    data/<dataset>/<version>/   your licensed copy   read-only; never leaves this machine
    built/<benchmark>/<set>/    a task set           benchmark.json, cases.jsonl, tasks/, shared/, score/
    runs/<run>/                 one agent's run      run.json, harbor/, results.jsonl, score.json

A task template is a question, one way of asking it, and how it is scored. A case fills it once; the same case can fill
several templates, which is how a benchmark asks one question in two ways. Together they are one atom task, which is an
ordinary Harbor task folder. A task set is the atom tasks that are run and scored together.

An adapter's two scripts are started as

    cases.py --data <folder> --set <name> --out <folder> --cache <folder>
    score.py --run <run folder> --out <file>

These arguments never change, so an old adapter keeps working: anything new arrives as a file in one of those folders.
cases.py writes into --out: cases.jsonl; files/<task>/, a case's own files, which may hold only the parts of a Harbor task
folder; shared/, large data that every task may mount; and score/, the truth for a score over the whole set, which no
task sees and score.py finds beside itself. score.py finds each agent's answer in its trial's artifacts/.

One more script is optional.

    parity.py --data <folder> --built <task set> --out <file> --cache <folder>

The parity rules are universal (`parity_rules.py`); parity.py is a descendant of them that says where the authors'
questions, answers and scores are.

A task may use an LLM as judge. Its tests call the model, as in any Harbor task: the key comes through [verifier.env] in
task.toml. The adapter also names the judge in [judge] of adapter.toml.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from medomni.pipeline.contracts.base import Contract, NonEmpty, Sha256, Slug, TaskSetRef, Version

CardName = "adapter.toml"
Better = Literal["higher", "lower"]
#: The protocol's version. It goes up only when an existing adapter would have to change.
PROTOCOL = 1


class Download(Contract):
    """One open file MedOmni may fetch for you, checked against its hash."""

    url: NonEmpty
    sha256: Sha256
    to: Annotated[str, StringConstraints(pattern=r"^[\w.-]+(/[\w.-]+)*$")]  # where it goes in the dataset's folder


class DataNeed(Contract):
    """One dataset an adapter reads, at one exact version. Never a path: the path is yours, not the recipe's."""

    name: Slug
    version: NonEmpty
    get: NonEmpty  # how a person gets a copy
    licensed: bool = True  # whether what is built from it must stay on this machine
    sets: tuple[Slug, ...] = ()  # only these sets need it (default: all)
    downloads: tuple[Download, ...] = ()


class Judge(Contract):
    """`[judge]` in `adapter.toml`: the LLM the tests call. Both may be Harbor variables, such as `${JUDGE_MODEL:-gpt-5.4}`,
    the same as in [verifier.env] of task.toml, so you can choose another judge."""

    model: NonEmpty
    url: NonEmpty  # `{{judge_host}}` in task.toml becomes its host, so the tests can reach it and nothing else
    sets: tuple[Slug, ...] = ()  # only these sets use it (default: all)


class Adapter(Contract):
    """`adapter.toml`: whose benchmark it is, the data it needs and the task sets it offers."""

    name: Slug
    version: Version
    title: NonEmpty
    authors: NonEmpty
    paper: NonEmpty
    source: NonEmpty  # the authors' repository, at the commit the adapter follows
    license: NonEmpty
    measure: NonEmpty  # the authors' official score, in their words
    better: Better = "higher"  # "lower" for an error rate and the like
    sets: dict[Slug, NonEmpty]  # task set -> what is in it
    data: tuple[DataNeed, ...] = ()
    judge: Judge | None = None
    parity: tuple[DataNeed, ...] = ()  # what only parity.py reads, such as the authors' published runs

    @model_validator(mode="after")
    def _known_sets(self):
        bad = {s for d in (*self.data, *self.parity) for s in d.sets} - set(self.sets)
        bad |= set(self.judge.sets if self.judge else ()) - set(self.sets)
        if bad:
            raise ValueError(f"it names sets the adapter does not offer: {', '.join(sorted(bad))}")
        return self

    def judge_of(self, set_name: str) -> Judge | None:
        return self.judge if self.judge and (not self.judge.sets or set_name in self.judge.sets) else None

    def needs(self, set_name: str) -> list[DataNeed]:
        return [d for d in self.data if not d.sets or set_name in d.sets]


class Case(Contract):
    """One line of `cases.jsonl`: what fills one template once. Its files, if any, are in `files/<task>/`."""

    template: Slug
    case: Slug  # our own id, never a patient id
    values: dict[Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")], str] = {}  # what goes into the blanks

    @property
    def task(self) -> str:
        return f"{self.template}-{self.case}"


class Built(Contract):
    """`benchmark.json`: what was built, and from what."""

    protocol: int = PROTOCOL
    benchmark: Slug
    set: Slug
    adapter: Version
    medomni: NonEmpty
    measure: NonEmpty
    better: Better
    data: dict[Slug, NonEmpty] = {}  # dataset -> version
    licensed: tuple[Slug, ...] = ()  # the datasets whose content must stay here
    tasks: int = Field(ge=1)
    tasks_sha256: Sha256  # over every file of every task, so two builds can be compared
    judge: Judge | None = None
    judge_host: str = ""  # the address the tests were built to reach
    recipe: str = ""  # the hash of the recipe, for a benchmark in the Core's form
    dummy: bool = False  # built from a dummy copy


class Judged(Contract):
    """The judge of a run. Its address is left out, since a score may leave this machine."""

    model: NonEmpty
    authors_model: str = ""
    route: Literal["local", "cloud"]


class Run(Contract):
    """`run.json`: which agent ran which tasks."""

    set: TaskSetRef
    agent: NonEmpty
    model: str | None = None
    harbor: NonEmpty
    tasks_sha256: Sha256  # the built tasks it ran on
    judge: Judged | None = None
    arm: Slug | None = None  # the arm it ran, on a set that has arms


class Result(Contract):
    """One line of `results.jsonl`: how one atom task ended. `failed` is our failure, never the agent's."""

    task: NonEmpty
    template: Slug | None = None  # only a set built from an adapter has these two
    case: Slug | None = None
    status: Literal["graded", "out_of_time", "failed"]
    why: str = ""
    rewards: dict[str, float] | None = None
    trial: str | None = None  # Harbor's folder for it, inside the run folder


class OfficialScore(Contract):
    """What an adapter's `score.py` writes: the authors' score, and the parts of it they also report."""

    value: float | None  # None when the authors' measure has no value for these answers
    parts: dict[str, float | None] = {}
    undefined: str = ""  # why it has none, such as an AUROC with no positive case

    @model_validator(mode="after")
    def _value_or_reason(self):
        if (self.value is None) != bool(self.undefined):
            raise ValueError("a score has a value, or the reason it is undefined")
        return self


class Comparison(Contract):
    """One parity check: our version beside the authors'."""

    against: str = ""  # what of the authors' it was compared with
    compared: int = Field(default=0, ge=0)
    same: int = Field(default=0, ge=0)
    explained: dict[NonEmpty, int] = {}  # reason -> how many differ for it; only questions may differ
    not_possible: str = ""  # why nothing could be compared

    @model_validator(mode="after")
    def _counts(self):
        if bool(self.compared) == bool(self.not_possible):
            raise ValueError("a comparison compares something, or says why it can't")
        if self.same + sum(self.explained.values()) > self.compared:
            raise ValueError("more the same or explained than compared")
        return self

    @property
    def result(self) -> str:
        return "not possible" if self.not_possible else "same" if self.same == self.compared else "different"

    @property
    def fails(self) -> bool:
        """It differs, and not every difference has its reason."""
        return self.same + sum(self.explained.values()) < self.compared


class Compared(Contract):
    """What an adapter's `parity.py` writes: every comparison, so none is left out in silence."""

    questions: Comparison
    answer_key: Comparison
    task_scores: Comparison
    benchmark_score: Comparison

    @model_validator(mode="after")
    def _only_questions_explained(self):
        if self.answer_key.explained or self.task_scores.explained or self.benchmark_score.explained:
            raise ValueError("only questions may differ for a reason; answers and scores must match")
        return self


class Parity(Compared):
    """`parity.json`: counts and reasons only."""

    protocol: int = PROTOCOL
    set: TaskSetRef
    adapter: Version
    medomni: NonEmpty
    tasks_sha256: Sha256


class Score(Contract):
    """`score.json`: the official score and what it was measured on. The one file of a run that may leave this machine."""

    protocol: int = PROTOCOL
    set: TaskSetRef
    agent: NonEmpty
    measure: NonEmpty
    better: Better
    value: float | None  # None when there is no score; then exactly one of the next two says why
    refused: str = ""  # our side failed
    undefined: str = ""  # the authors' measure has no value for these answers
    parts: dict[str, float | None] = {}
    tasks: int
    adapter: Version
    medomni: NonEmpty
    harbor: NonEmpty
    data: dict[Slug, NonEmpty] = {}
    tasks_sha256: Sha256
    recipe: str = ""  # with tasks_sha256, the fingerprint: two labs with the same two hashes can compare scores
    dummy: bool = False  # on a dummy copy, so the score says nothing about the agent
    arm: Slug | None = None
    judge: Judged | None = None

    @model_validator(mode="after")
    def _value_or_reason(self):
        if sum((self.value is not None, bool(self.refused), bool(self.undefined))) != 1:
            raise ValueError("a score has a value, or one reason there is none")
        return self


class _Folder:
    def __init__(self, root: Path):
        self.root = Path(root)


class AdapterFolder(_Folder):
    """`adapters/<benchmark>/`"""

    @property
    def card(self) -> Path: return self.root / CardName
    @property
    def templates(self) -> Path: return self.root / "templates"
    @property
    def cases(self) -> Path: return self.root / "cases.py"
    @property
    def score(self) -> Path: return self.root / "score.py"
    @property
    def parity(self) -> Path: return self.root / "parity.py"


class BuiltFolder(_Folder):
    """`built/<benchmark>/<set>/`"""

    @property
    def card(self) -> Path: return self.root / "benchmark.json"
    @property
    def cases(self) -> Path: return self.root / "cases.jsonl"
    @property
    def tasks_file(self) -> Path: return self.root / "tasks.jsonl"  # the Core's form: each task as the scorer gets it
    @property
    def recipe(self) -> Path: return self.root / "recipe"  # the Core's form: the recipe that built these tasks
    @property
    def files(self) -> Path: return self.root / "files"  # only while building: each case's files move into its task
    @property
    def tasks(self) -> Path: return self.root / "tasks"
    @property
    def shared(self) -> Path: return self.root / "shared"  # a task's compose file mounts it as ../../../shared
    @property
    def score(self) -> Path: return self.root / "score"  # score.py, and any truth cases.py puts beside them
    @property
    def parity(self) -> Path: return self.root / "parity.json"

    def folders(self, arm: str | None = None) -> list[Path]:
        """The task folders of one arm, or of a set without arms."""
        return sorted((self.tasks / arm if arm else self.tasks).iterdir())


class RunFolder(_Folder):
    """`runs/<run>/`"""

    @property
    def card(self) -> Path: return self.root / "run.json"
    @property
    def harbor(self) -> Path: return self.root / "harbor"
    @property
    def results(self) -> Path: return self.root / "results.jsonl"
    @property
    def score(self) -> Path: return self.root / "score.json"


#: The parts of a Harbor task folder a template may hold. Any other file beside them is text for a blank.
TASK_PARTS = ("instruction.md", "task.toml", "environment", "tests", "solution")
#: The two files whose blanks are filled. Everything else that differs between cases is a file of the case.
WITH_BLANKS = ("instruction.md", "task.toml")
#: `{{name}}` is a value of the case; `{{name.ext}}` is a text file beside the template.
BLANK = re.compile(r"\{\{([a-z][a-z0-9_]*(?:\.[a-z]+)?)\}\}")
#: The one blank MedOmni fills itself: the host of the set's judge.
JUDGE_HOST = "judge_host"
#: Files every template of an adapter starts from.
COMMON = "common"


def write_json(path: Path, record: Contract) -> None:
    path.write_text(json.dumps(record.model_dump(mode="json"), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def write_lines(path: Path, records) -> None:
    path.write_text("".join(json.dumps(r.model_dump(mode="json")) + "\n" for r in records), encoding="utf-8")
