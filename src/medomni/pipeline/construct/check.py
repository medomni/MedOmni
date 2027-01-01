"""Does this recipe keep its two promises, privacy and parity? It runs the Core's eight rules, whatever way the authors build.

    python -m medomni.pipeline.construct.check   (as a command it comes with the Pipeline; today: `check.recipe`)

Each rule gets a list of problems, and an empty list is a pass. There is nothing in between: no warning, and no "not
checked". Unlike a build, it doesn't stop at the first problem, so that one run shows everything there is to fix. A
message names a file or a task, and never what was found in it.

"The same tasks" builds three times: here, then as another lab would (another process, another place for the data,
another time zone and another order of Python's sets), and once more with the cache of the first build.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from medomni.core import promises
from medomni.core.promises import RULES
from medomni.pipeline.checks import parity, privacy
from medomni.pipeline import benchmarks
from medomni.pipeline.construct import task_set as b

STOPPED = 3  # how the second lab's process ends when a rule or the builder stopped it
MOST = 3  # problems shown for each rule; the rest are counted


class Report(dict):
    """rule -> problems, for the Core's eight rules and for "Builds" (is the folder a recipe that builds at all).

    `conditions` are no problems: they are what a licence asks of you, in its policy's words, and you answer for them.
    """

    def __init__(self) -> None:
        super().__init__({rule: [] for rule in (b.BUILDS, *RULES)})
        self.conditions: list[str] = []
        self.tasks = 0

    @property
    def passed(self) -> bool:
        return not any(self.values())

    def add(self, found: b.Problems, task: str = "") -> None:
        for rule, problems in found.items():
            self[rule] += [f"{task}: {p}" if task else p for p in problems]

    def shorten(self) -> None:
        for rule, problems in self.items():
            self[rule] = problems[:MOST] + ([f"and {len(problems) - MOST} more"] if len(problems) > MOST else [])


def recipe(folder: Path, set_: str, copies: Path, *, elsewhere: tuple[Path, Path] | None = None, judge: str = "", cache: Path | None = None) -> Report:
    """Check one task set of the benchmark in `folder`, with the datasets in `copies`.

    `elsewhere` is a second copy of the recipe and of the data in another place, as another lab would have them.
    Without it, the second build reads the same copy, handed to the builder under another path.
    """
    report = Report()
    try:
        card = benchmarks.card(folder)
        wanted, models = b.needed(card, set_), b.judges(card, set_, judge)
        report.add(b.before(folder, card, set_, copies, models))
        report.conditions = b.conditions(card, set_, copies, models)
    except ValueError as e:  # a broken benchmark.toml or dataset package: the words are ours, and safe
        report.add({b.BUILDS: [str(e)]})
        return report
    if any(report[rule] for rule in (b.BUILDS, privacy.ONLY_NAMED, privacy.PUBLIC, privacy.PLACES, parity.RIGHT_DATA)):
        return report  # nothing may be built. A recipe that holds data is built all the same, to show every problem at once
    state = b._state(folder)
    with tempfile.TemporaryDirectory() as tmp:
        first = _build(folder, set_, copies, Path(tmp) / "a", judge, report, card)
        report.add({privacy.NO_DATA: _without_data(folder, set_, wanted, Path(tmp) / "none", judge)
                    or _without_data(folder, set_, wanted, Path(tmp) / "empty", judge, like=copies)})
        if first is not None:
            there, their_copies = elsewhere or (folder, copies)
            builds = {"the first build": first, "a build in another lab": _as_another_lab(there, set_, their_copies, Path(tmp) / "b", judge, report),
                      "a second build with the same cache": _build(folder, set_, copies, Path(tmp) / "a", judge, None, card)}
            if cache and cache.is_dir():  # what your cache holds from earlier builds must not decide the tasks
                shutil.copytree(cache, Path(tmp) / "c" / "cache")
                builds["a build with your cache"] = _build(folder, set_, copies, Path(tmp) / "c", judge, None, card)
            report.add({parity.SAME_TASKS: parity.same_tasks(builds)})
    report.add({privacy.NO_DATA: b.written(folder, state)})  # a recipe is only read: what a builder writes into it would be published
    report.shorten()
    return report


def same_as(mine: Path, theirs: Path) -> list[str]:
    """Did another lab build the same tasks? `mine` is your built set, and `theirs` the fingerprint.json they sent you.

    An empty list means yes, and your two scores compare. Nothing of the tasks is needed for this, only the two files.
    """
    read = lambda file: promises.Fingerprint.model_validate_json(Path(file).read_text(encoding="utf-8"))  # noqa: E731
    return promises.differences(read(mine / "fingerprint.json"), read(theirs))


def _build(folder: Path, set_: str, copies: Path, tmp: Path, judge: str, report: Report | None, card, why: list | None = None) -> str | None:
    """Build once into `tmp`, and give the hash of what came out. With a report, every task is checked too."""
    out, cache = tmp / "set", tmp / "cache"
    shutil.rmtree(out, ignore_errors=True)
    cache.mkdir(parents=True, exist_ok=True), out.mkdir()
    built, licensed, ids = [], b.licensed(card, set_, copies), b.ids_of(card, set_)
    try:
        with b.handed(card, set_, copies) as given:
            maker = benchmarks.builder(folder)(folder, set_, given, cache, judge)
            for t, where in b.tasks(maker, out):
                built.append(t)
                if report is not None and where.is_dir():
                    found = b.one(t, where, licensed=licensed, models=[judge] if judge else [], ids=ids)
                    report.add(found, b.shown(t, found))
        hash_ = b.hash_of(out, built)
    except ValueError as e:  # ours: the words are safe. A builder's own error comes as Refused, with its kind only
        if report is not None:
            report.add({b.BUILDS: [f"the build stopped: {e}"]})
        if why is not None:
            why.append(str(e))
        return None
    if report is not None:
        report.tasks = len(built)
        report.add(b.whole(built, out, card.sets[set_].tasks))
    return hash_


def _as_another_lab(folder: Path, set_: str, copies: Path, tmp: Path, judge: str, report: Report) -> str | None:
    """The hash of a build in a new process: another order of Python's sets, another time zone, a new cache.

    If it stopped, the report says why, in our own words."""
    tmp.mkdir(parents=True)
    env = {**os.environ, "PYTHONHASHSEED": "20261228", "TZ": "Pacific/Kiritimati", "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    done = subprocess.run([sys.executable, "-B", "-m", "medomni.pipeline.construct.check", str(folder), set_, str(copies), str(tmp), judge],
                          env=env, capture_output=True, text=True)
    if done.returncode:  # 3: our own words. Any other error may quote the data, so only the fact is told
        said = done.stderr.strip().splitlines()[-1] if done.returncode == STOPPED and done.stderr.strip() else "it ended with an error"
        report.add({parity.SAME_TASKS: [f"the build in another lab stopped: {said}"]})
    return done.stdout.strip().splitlines()[-1] if done.returncode == 0 and done.stdout.strip() else None


def _without_data(folder: Path, set_: str, wanted: list, tmp: Path, judge: str, like: Path | None = None) -> list[str]:
    """A recipe that still gives tasks without the data has the data inside it. With `like`, the data is there by
    name only: every file of your copy, and nothing in it. That finds a builder which only asks whether a file exists."""
    copies, out = tmp / "data", tmp / "set"
    for d in wanted:
        (copies / d.name).mkdir(parents=True)
        for folder_, _, names in os.walk(like / d.name, followlinks=True) if like else ():
            for name in names:
                (copies / d.name / Path(folder_).relative_to(like / d.name)).mkdir(parents=True, exist_ok=True)
                (copies / d.name / Path(folder_).relative_to(like / d.name) / name).touch()
    out.mkdir(parents=True, exist_ok=True), (tmp / "cache").mkdir()
    here = Path.cwd()
    try:
        made = sum(1 for _ in benchmarks.builder(folder)(folder, set_, copies, tmp / "cache", judge).build(out) or ())
    except (Exception, SystemExit):
        made = 0
    finally:
        os.chdir(here)
        shutil.rmtree(tmp, ignore_errors=True)
    return [f"{made} tasks were built without any data, so the recipe holds them"] if made else []


if __name__ == "__main__":  # the second lab: build, and print the hash only
    folder_, set__, copies_, tmp_, judge_ = sys.argv[1:6]
    why_: list[str] = []
    print(_build(Path(folder_), set__, Path(copies_), Path(tmp_), judge_, None, benchmarks.card(Path(folder_)), why_) or "")
    if why_:
        print(" ".join(why_[0].split()), file=sys.stderr)
        sys.exit(STOPPED)
