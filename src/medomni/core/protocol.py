"""The MedOmni protocol, version 2: the form of a recipe.

    recipe + licensed data = the complete tasks

This one line is what MedOmni is for. Licensed data can't be shared, so neither can tasks made from it. A recipe can.
It is everything about a benchmark except the data: its questions, the rules that pick from the data, the code that
builds the tasks, and the score. Whoever has the same data and the recipe gets the same tasks back, and nobody had to
share a patient.

A recipe is one folder with three files that MedOmni reads. That is the whole protocol:

    benchmarks/<benchmark>/     Recipe
        benchmark.toml          the facts      Card           whose benchmark it is, and which data it needs
        builder.py              the tasks      TaskBuilder    data in, finished tasks out
        score.py                the score      Scorer         results in, one score out
        ...                     whatever the builder reads: questions, rules, code

    your data ──> builder ──> tasks ──> Harbor runs the agent and each task's tests ──> scorer ──> score

MedOmni asks two things of a recipe, and only these two. Both are in core/promises.py, by name; the checks are in pipeline/checks:

1. Privacy. No licensed data leaves your machine: none is in the recipe, and none gets out of a task or a score.
2. Parity. With the right version of the data, it gives back every task of a set, the same each time, in every lab.

Whether a task is set correctly is not MedOmni's business: an answer the agent can see, an unfair score.

How the tasks are made is the authors' business. One team fills a list of questions into a text, one picks patients
with rules, one runs a simulator. So the protocol has no words for patients, labels or templates. It knows only a
builder, which goes from the data to finished tasks in its own way. This comes from MedOmni 0.3: there, too, whoever
follows the builder's interface can bring their own way of building.

A native benchmark is designed here. An adapted one existed before, and was converted. Both have the same form, and
MedOmni treats them the same.

Three ideas decide what belongs in this file:

1. Smallest shared interface. A thing is here only if a benchmark and MedOmni must agree on it. How MedOmni downloads,
   checks, runs and stores is its own business, and can change without touching any benchmark.
2. The authors are right. An adapted benchmark is carried over as it is, even where it looks wrong. We don't fix a
   question, an answer or a scoring rule, because then the score would no longer be theirs.
3. Data stays home. A benchmark's folder names its data and never contains any. What is built from licensed data
   stays on the machine it was built on.

Before you add something here, ask how many benchmarks need it. If it is one, it belongs in that benchmark's folder.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, ClassVar, Literal

from pydantic import Field, StringConstraints, model_validator

from medomni.core import Contract, Inside, NonEmpty, Sha256, Slug, Version

#: Goes up only when existing benchmarks would have to change. With hundreds of them, that should almost never happen.
#:   1  December 2026. A benchmark was two scripts that passed files in fixed folders. Never released.
#:   2  December 2026. A benchmark is a folder with a builder and a scorer. Everything else is MedOmni's pipeline.
PROTOCOL = 2


# ---- the recipe, and the tasks it gives ----------------------------------------------------------------------------------


class Recipe(Contract):
    """A benchmark's folder that follows this protocol:  recipe + licensed data = the complete tasks.

    Every tool of MedOmni takes a Recipe. It is only a folder and the names of its three files, and that is the point:
    a recipe is nothing more than what a person can read and anyone may have.
    """

    CARD: ClassVar[str] = "benchmark.toml"
    BUILDER: ClassVar[str] = "builder.py"
    SCORER: ClassVar[str] = "score.py"

    folder: Path

    @model_validator(mode="after")
    def _has_its_three_files(self) -> Recipe:
        missing = [name for name in (self.CARD, self.BUILDER, self.SCORER) if not (self.folder / name).is_file()]
        if missing:
            raise ValueError(f"{self.folder.name} is no recipe: it has no {' and no '.join(missing)}")
        return self


FolderName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@-]*$")]


class BuiltTask(Contract):
    """One finished task: a folder that Harbor can run, and what the score must know about it.

    The folder is a normal Harbor task, with task.toml, instruction.md, environment/ and tests/test.sh. Everything in
    it but tests/ and solution/ may be seen by the agent. Three things in it matter to MedOmni's checks:

    - task.toml closes the network when the data is licensed: `network_mode = "no-network"` under `[environment]`, and
      under `[verifier.environment]` if the tests run apart. See pipeline/checks/privacy.py.
    - solution/solve.sh writes the right answer, as Harbor's oracle agent wants it. solution/wrong.sh, if there is
      one, writes a wrong answer. An author's review of the score runs them (pipeline/review).
    - Every file under tests/ and solution/ counts as an answer file. `answers` is for others that give the answer away.
    """

    name: FolderName  # its folder. It shows in logs, so with real patients it is better not their id
    arm: Slug | None = None  # the same task under different conditions, such as with and without encoders. A run uses one
    about: dict[str, Any] = {}  # for the score only, such as the right answer or the task's group. Never written into the folder
    answers: tuple[Inside, ...] = ()  # more files of the folder that give the answer away, beside tests/ and solution/
    # A task that predicts may give the moment of the prediction. An author's review can then look for later dates.
    until: datetime | None = None


class TaskBuilder(ABC):
    """Turns licensed data into finished tasks. Every benchmark has one, in builder.py.

    builder.py holds exactly one class of this kind. MedOmni finds it by its type, whatever its name.

    What MedOmni can't check: a builder is the authors' code, and it runs as a normal program on your machine, with your
    data in reach. "Read only" below is a rule for its authors, not a lock. Read a builder before you run it, as you
    would read any code that touches licensed data.

    Most benchmarks don't start here. They use a builder that exists, and write only what is their own:

        medomni.pipeline.construct.templates    questions with blanks, filled once per case
        the builder of MedOmni-Bench            patients chosen by rules

    Start here when neither fits. This is a whole builder, for tasks that the authors already made:

        class Copy(TaskBuilder):
            name, version = "copy", "1"

            def build(self, out):
                for task in sorted((self.data / "their-dataset/tasks").iterdir()):
                    shutil.copytree(task, out / "tasks" / task.name)
                    yield BuiltTask(name=task.name)

    The same data must always give the same tasks: no clock, and no random choice without a fixed seed.
    """

    name: str
    version: str  # goes up when the same recipe and data would give other tasks

    def __init__(self, recipe: Path, set: str, data: Path, cache: Path, judge: str = ""):
        self.recipe = recipe  # the benchmark's folder
        self.set = set  # which task set to build, one of `sets` in benchmark.toml
        self.data = data  # a folder with each dataset benchmark.toml names: self.data / "<dataset name>". Read only
        self.cache = cache  # stays between builds, for slow work. Deleting it may cost time, never results
        self.judge = judge  # the host of the LLM as judge, for the tasks whose tests may call it

    @abstractmethod
    def build(self, out: Path) -> Iterable[BuiltTask]:
        """Write every task of the set to out/tasks/<name>/, and yield it once it is written.

        Yield them one at a time: MedOmni checks each as it comes, so 30,000 tasks need no more memory than ten. With
        arms, the folder is out/tasks/<arm>/<name>/. What is too big to copy into every task, such as a database, goes
        once into out/shared/. The agent can see all of that, so an answer never goes there.

        Stop with an error if a task can't be built. A missing task would change the score without anybody noticing.
        """


# ---- the work: what a benchmark does ----------------------------------------------------------------------------------


class Scorer(ABC):
    """Turns the results of one run into the authors' score. Every benchmark has one, in score.py.

    Why it is apart from the tests of a task: the tests see one task, and many scores need all of them, such as an
    AUROC or an average over groups.

    What it must not do: call a model, read an API key, or know which agent is being tested. A benchmark that knows who
    is answering can't be fair.

        class Accuracy(Scorer):
            def score(self, results):
                return Score(value=100 * mean(r.reward for r in results))
    """

    def __init__(self, recipe: Path, set: str, data: Path, cache: Path):
        self.recipe, self.set, self.data, self.cache = recipe, set, data, cache  # the same as a builder gets

    @abstractmethod
    def score(self, results: list[Result]) -> Score:
        """The authors' official score for one agent's run, under one arm.

        `results` has every task of the set, always. A task the agent didn't finish is there too, because leaving it
        out would raise the score of an agent that gives up. What such a task counts is the authors' decision; most
        count it as 0, which is what `Result.reward` gives.

        Follow the authors' own code, also in how it rounds, weights and averages. If they left a dataset out of the
        mean, leave it out here.
        """


class Result(Contract):
    """How one task ended for one agent. MedOmni makes these; a scorer reads them.

    There are two ways to check an answer, and a benchmark may use either:

    - The task's own tests check it in Harbor, and write a reward. Most adapted benchmarks do this.
    - The tests only check the form, and the scorer compares the agent's file in `folder` with the right answer in
      `task.about`. MedOmni-Bench does this, so that the agent's side of a task holds no answer. The task still has a
      solution/solve.sh, which no agent sees: a review of the score needs it to play the agent that is always right.

    The agent's files are in `folder` only if task.toml names them: `artifacts = [{ source = "/workspace/answer.json" }]`
    gives `folder / "artifacts/workspace/answer.json"`.

    Why `finished` and `rewards` are separate: an agent that ran out of time may still have left something the tests
    could score. Some authors count it and some don't. We pass on both facts and let the scorer follow its authors.

    A task that failed on our side, such as a container that didn't start, never gets here. MedOmni gives no score at
    all until it has been run again, because our mistake must not lower an agent's score.
    """

    task: BuiltTask
    finished: bool  # False: the agent ran out of time
    rewards: dict[str, float] = {}  # what the task's tests wrote; "reward" is the main one
    folder: Path  # what is left of the task: artifacts/ has the agent's files, verifier/ what the tests wrote

    @property
    def reward(self) -> float:
        """The main reward, or 0 for a task that was not finished: what most authors count."""
        return self.rewards.get("reward", 0.0) if self.finished else 0.0


class Score(Contract):
    """The authors' official score: one number, or the reason there is none.

    Why one number: papers report many, and picking the best afterwards is how results get misread. The card names the
    official one before anybody runs. The others go in `parts`. A benchmark whose authors give no overall number, such
    as MedOmni-Bench with one score per question, says so in `no_value` and puts every score in `parts`.

    Why a reason: some measures have no value for some answers, such as an AUROC when no patient died. That is not 0,
    and writing 0 would be a claim about the agent. So a missing value always says why.

    This is the only thing that may leave the machine. Never put a patient's details in it, not even in `no_value`.
    No part is named by a patient's id or by a task: MedOmni refuses such a score (pipeline/checks/privacy.py).
    """

    value: float | None
    parts: dict[str, float | None] = {}  # the authors' other numbers, by name
    no_value: str = ""  # why there is no value; empty when there is one

    @model_validator(mode="after")
    def _a_number_or_a_reason(self) -> Score:
        """Exactly one of the two, and a real number: NaN compares as neither better nor worse, so it would pass any check."""
        if (self.value is None) == (not self.no_value):
            raise ValueError("a score has a value or a reason for none, and not both")
        if any(v is not None and not math.isfinite(v) for v in (self.value, *self.parts.values())):
            raise ValueError("a score is a finite number")
        return self


# ---- the facts: what benchmark.toml says -----------------------------------------------------------------------------------


class Download(Contract):
    """One open file, with the hash it must have. An address can change what it serves; a hash can't."""

    url: NonEmpty
    sha256: Sha256
    to: Inside  # its path in the dataset's folder


class Data(Contract):
    """One dataset a benchmark needs, by name and exact version.

    Why never a path: the file is public and the same for everyone, while the place of your copy is yours alone.

    Why the card doesn't say whether the data is licensed: a benchmark must not decide its own safeguards. Data is
    licensed unless its dataset's policy says "open", or MedOmni itself fetched it from the public `downloads` below.
    See pipeline/checks/privacy.py.
    """

    name: Slug
    version: NonEmpty  # another version gives other cases, so MedOmni builds from exactly this one or not at all
    get: NonEmpty  # one sentence for a person: how to get a copy
    sets: tuple[Slug, ...] = ()  # only these task sets need it; empty means all
    downloads: tuple[Download, ...] = ()  # public files with their hashes. A copy that MedOmni fetched from these is open data


class Judge(Contract):
    """The LLM that a task's tests call, for benchmarks whose authors score with one.

    The tests call it the way Harbor does. It is named here for two reasons: it reads what the agent wrote, which may
    come from licensed data, and another judge gives another score. In task.toml, MedOmni fills {{judge_host}} with its
    address, so that the tests can reach the judge and nothing else.
    """

    model: NonEmpty
    url: NonEmpty
    sets: tuple[Slug, ...] = ()


class TaskSet(Contract):
    """One task set of a benchmark, as benchmark.toml names it.

    Why the number of tasks is written down: a case that is lost on one machine, such as a file that couldn't be read,
    changes the score without anybody noticing. With the number here, every machine notices.
    """

    about: NonEmpty  # what is in it, in one sentence
    tasks: int = Field(gt=0)  # how many tasks it has, under each arm


class Card(Contract):
    """benchmark.toml: what a person wants to know before running anything.

    Why a file and not code: MedOmni can list hundreds of benchmarks, and say what each needs, without running any of
    their code. So can you, in any text editor.
    """

    protocol: Literal[2]  # the version of this file that the benchmark was written for
    name: Slug  # the same as the folder
    kind: Literal["native", "adapted"]
    version: Version  # of this folder. It goes up when the tasks or the score change
    title: NonEmpty
    authors: NonEmpty
    paper: str = ""
    source: str = ""  # adapted only: the authors' code, at the exact commit this folder follows
    license: NonEmpty
    measure: NonEmpty  # the one official score, in the authors' words
    better: Literal["higher", "lower"] = "higher"
    sets: dict[Slug, TaskSet]
    data: tuple[Data, ...] = ()  # every task set needs at least one: tasks come from data
    judge: Judge | None = None
    parity: tuple[Data, ...] = ()  # only for comparing with the authors' version

    @model_validator(mode="after")
    def _credit(self) -> Card:
        """An adapted benchmark is somebody else's work, so it always says whose and which version."""
        if self.kind == "adapted" and not (self.paper and self.source):
            raise ValueError("an adapted benchmark needs `paper` and `source`")
        return self

    @model_validator(mode="after")
    def _its_data_fits(self) -> Card:
        """Each dataset once, and only for task sets that exist: a misspelled set would silently need no data."""
        names = [d.name for d in self.data]
        if len(set(names)) != len(names):
            raise ValueError("a dataset is named twice in `data`")
        unknown = sorted({s for d in (*self.data, *self.parity) for s in d.sets} - set(self.sets))
        if unknown:
            raise ValueError(f"`data` names a task set that isn't in `sets`: {', '.join(unknown)}")
        return self
