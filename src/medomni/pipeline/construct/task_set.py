"""Build one task set from a recipe and your data. The first problem stops the build, and nothing half-made is left.

Every rule is named by the Core (core/promises.py) and checked in pipeline/checks. This file only brings each rule what it needs, and files each problem
under its rule, so that `build` (stop at the first problem) and `check.py` (show them all) can never disagree.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import yaml
from pydantic import ValidationError

import medomni
from medomni.core.protocol import BuiltTask, Card, TaskBuilder
from medomni.core import promises
from medomni.pipeline.checks import parity, policy, privacy
from medomni.pipeline import benchmarks, data
from medomni.pipeline.families.dummy.datasets import MARKER, MARKER_TEXT, is_dummy

Problems = dict[str, list[str]]  # rule -> what is wrong
BUILDS = "Builds"  # no rule of the Core: the folder is no recipe yet, or its builder stopped


class Refused(ValueError):
    """Nothing was built, and the message says what to fix."""


def needed(card: Card, set_: str) -> list:
    if set_ not in card.sets:
        raise Refused(f"{card.name} has no task set '{set_}'; it has {', '.join(sorted(card.sets))}")
    return privacy.named(card, set_)


def licensed(card: Card, set_: str, copies: Path) -> bool:
    """Does this set use licensed data? A fact decides, never the card: see privacy.licensed."""
    return any(_licensed(d, copies) for d in needed(card, set_))


def _licensed(d, copies: Path) -> bool:
    return privacy.licensed(benchmarks.policy(data.package(d.name)), data.fetched(d, copies / d.name))


@contextmanager
def handed(card: Card, set_: str, copies: Path) -> Iterator[Path]:
    """A folder with the datasets that this set names, and no other. What a card doesn't name, its builder is not given.

    So a card can't leave a dataset out and use it all the same. This is not a lock: a builder is a program, and one
    that looks for your data elsewhere on the machine will find it. It stops the careless case, and makes the other
    one visible in the builder's code. The folder is new for every build, so a task that names it differs from build
    to build, and "The same tasks" stops it.
    """
    with tempfile.TemporaryDirectory(prefix="medomni-data-") as tmp:
        for d in needed(card, set_):
            if (copies / d.name).exists():
                (Path(tmp) / d.name).symlink_to((copies / d.name).resolve(), target_is_directory=True)
        yield Path(tmp)


def judges(card: Card, set_: str, judge: str = "") -> list[str]:
    """The addresses of the judge: the one in benchmark.toml, and the one this build was started with."""
    named = card.judge.url if card.judge and (not card.judge.sets or set_ in card.judge.sets) else ""
    return [a for a in dict.fromkeys((named, judge)) if a]


def conditions(card: Card, set_: str, copies: Path, addresses: list[str]) -> list[str]:
    """What the licences ask of you before the models at these addresses read the data. It stops nothing: you answer
    for it. Whoever starts a run calls it with the address of the agent's model, and prints what it says."""
    return [c for d in needed(card, set_) if _licensed(d, copies)
            for c in privacy.conditions(d.name, benchmarks.policy(data.package(d.name)), addresses)]


@contextmanager
def read_only(folder: Path) -> Iterator[None]:
    """A recipe is only read. A builder that writes into it, such as a list of the chosen patients for debugging, would
    put licensed data into the folder that is published afterwards. So the build is refused, and says which file."""
    before_ = _state(folder)
    yield
    changed = written(folder, before_)
    if changed:
        raise Refused(changed[0])


def written(folder: Path, before_: dict[str, str]) -> list[str]:
    after = _state(folder)
    changed = sorted(n for n in before_.keys() | after.keys() if before_.get(n) != after.get(n))
    return [f"the builder changed the recipe while it built, such as {changed[0]}; a recipe is only read"] if changed else []


def _state(folder: Path) -> dict[str, str]:
    """Every file of a recipe with a hash of its content. Python's own compiled files don't count."""
    files = (f for f in folder.rglob("*") if (f.is_file() or f.is_symlink()) and "__pycache__" not in f.parts)
    return {f.relative_to(folder).as_posix(): "link" if f.is_symlink() else hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def before(folder: Path, card: Card, set_: str, copies: Path, models: list[str] | None = None) -> Problems:
    """What must hold before anything is built: the folder is a recipe that holds no data, the set names its data,
    each dataset is there in the right version, licensed data has a policy, and every model that will read it may.
    `models` are the addresses of the judge and, for a run, of the agent's model."""
    ids = ids_of(card, set_)
    in_data = _in_data(folder, card, set_, copies, ids)
    found: Problems = {BUILDS: [], privacy.NO_DATA: privacy.no_data(folder, ids, in_data), privacy.ONLY_NAMED: privacy.only_named(card, set_),
                       privacy.PUBLIC: [], privacy.PLACES: [], parity.RIGHT_DATA: []}
    if card.name != folder.name:
        found[BUILDS].append(f"benchmark.toml says the name is {card.name}, and the folder is {folder.name}")
    for part in (benchmarks.builder, benchmarks.scorer):
        try:
            part(folder)
        except ValueError as e:
            found[BUILDS].append(str(e))
    for d in needed(card, set_):
        rules, copy = benchmarks.policy(data.package(d.name)), copies / d.name
        got = data.fetched(d, copy)
        if d.downloads and rules is None and not got:
            found[privacy.PUBLIC].append(f"{d.name} is public, and MedOmni has not fetched it: only a copy that MedOmni fetched itself from the "
                                         "addresses under `downloads` counts as public (data.fetch)")
            continue
        found[privacy.PUBLIC] += privacy.public(d.name, rules, got)
        if privacy.licensed(rules, got):
            found[privacy.NO_DATA] += privacy.ids_named(d.name, rules)
            found[privacy.PLACES] += privacy.readers(d.name, rules, models or [])
        if not got:  # a fetched copy is its version: every file has the hash that the card names
            found[parity.RIGHT_DATA] += parity.right_data(d.name, d.version, data.copy_version(d.name, copy) if copy.exists() else "", d.get)
    return found


def tasks(builder: TaskBuilder, out: Path) -> Iterator[tuple[BuiltTask, Path]]:
    """Each task as the builder writes it, with its folder."""
    for t in _made(builder, out):
        if not isinstance(t, BuiltTask):
            raise Refused(f"build() of the builder gave a {type(t).__name__}; it must yield a BuiltTask for each task")
        yield t, out / "tasks" / (t.arm or "") / t.name


def folders(out: Path, built: list[BuiltTask]) -> list[str]:
    """Every entry that a build left under tasks/, as "<name>" or "<arm>/<name>": what parity.all_tasks compares with
    the tasks that the builder named."""
    root, arms = out / "tasks", {t.arm for t in built if t.arm}
    tops = sorted(root.iterdir()) if root.is_dir() else []
    return [f"{top.name}/{p.name}" if top.name in arms and top.is_dir() else top.name
            for top in tops for p in (sorted(top.iterdir()) if top.name in arms and top.is_dir() else [top])]


def _made(builder: TaskBuilder, out: Path) -> Iterator[BuiltTask]:
    """The builder's tasks. If its own code stops, the build is refused with the kind of error only: with licensed data,
    the words of an error may quote a record."""
    here = Path.cwd()
    try:
        yield from builder.build(out) or ()  # a build() that forgot to yield gives None: no tasks, which "All tasks" reports
    except Refused:
        raise
    except ValidationError as e:  # a task or a score that isn't valid. Its fields are named, never its values
        raise Refused("the builder made something that isn't valid: " + "; ".join(f"`{'.'.join(map(str, x['loc']))}` {x['msg']}" for x in e.errors())) from None
    except (Exception, SystemExit) as e:  # a builder that calls exit() must not end MedOmni
        where = traceback.extract_tb(e.__traceback__)[-1]
        raise Refused(f"the builder stopped: {type(e).__name__} at {Path(where.filename).name}:{where.lineno}") from None
    finally:
        os.chdir(here)  # a builder that changes the folder must not move MedOmni


def one(t: BuiltTask, folder: Path, *, licensed: bool, models: list[str] | None = None, ids: tuple[str, ...] = ()) -> Problems:
    """The Core's rules on one task: its network is closed, and its name is no patient's id."""
    compose, parsed = next(folder.glob("environment/docker-compose.y*ml"), None), None
    if compose is not None:
        try:
            parsed = yaml.safe_load(compose.read_text(encoding="utf-8"))
        except (yaml.YAMLError, UnicodeDecodeError, OSError):
            parsed = None
        parsed = parsed if isinstance(parsed, dict) else {}  # a compose file that can't be read closes nothing
    return {privacy.CLOSED: privacy.closed(folder, licensed, models or [], parsed), privacy.PLACES: privacy.no_ids([t.name], ids, "tasks") if licensed else []}


def shown(t: BuiltTask, found: Problems) -> str:
    """The name of a task for a message. A name that looks like a patient's id is never repeated."""
    return "a task" if found.get(privacy.PLACES) else t.name


def whole(built: list[BuiltTask], out: Path, expected: int) -> Problems:
    """What only the whole set can show: every task is there, once."""
    return {parity.ALL_TASKS: parity.all_tasks(expected, built, folders(out, built))}


def _in_data(folder: Path, card: Card, set_: str, copies: Path, ids: tuple[str, ...]) -> set[str] | None:
    """Which of the recipe's id-like values are patients of your copies. None: one copy could not be searched.

    Each copy is searched where its own policy says its patients are written down (`id_files`), and over every file
    where it says nothing. One copy that can't be searched makes the answer None for all of them, because a value that
    was not found in the rest may be in that one.
    """
    found: set[str] = set()
    looked = False
    for d in needed(card, set_):
        copy = copies / d.name
        if not copy.exists():  # without the data, nobody can look
            continue
        here = data.occurs(privacy.id_like(folder, ids), [copy], policy.id_files(benchmarks.policy(data.package(d.name))))
        if here is None:
            return None
        found, looked = found | here, True
    return found if looked else None


def ids_of(card: Card, set_: str) -> tuple[str, ...]:
    """What a patient's id looks like in the datasets of this set, from their policies."""
    return tuple(i for d in needed(card, set_) for i in policy.ids(benchmarks.policy(data.package(d.name))))


def build(folder: Path, set_: str, copies: Path, cache: Path, out: Path, judge: str = "") -> promises.Fingerprint:
    """Build `set_` of the benchmark in `folder` to `out`. `copies` has each dataset by name."""
    try:
        card = benchmarks.card(folder)
        models = judges(card, set_, judge)
        _stop(before(folder, card, set_, copies, models))
    except ValueError as e:  # ours, such as a dataset's package that can't be read: the words are safe
        raise Refused(str(e)) from None
    partial = out.with_name(out.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    ids, closed = ids_of(card, set_), licensed(card, set_, copies)
    try:
        with handed(card, set_, copies) as given, read_only(folder):
            maker, built = benchmarks.builder(folder)(folder, set_, given, cache, judge), []
            for t, where in tasks(maker, partial):
                if where.is_dir():  # a task without its folder is a problem of the whole set, below
                    found = one(t, where, licensed=closed, models=[judge] if judge else [], ids=ids)
                    _stop(found, shown(t, found))
                built.append(t)
        _stop(whole(built, partial, card.sets[set_].tasks))
        print_ = fingerprint(folder, card, set_, maker, partial, built)
        if any(is_dummy(copies / d.name) for d in needed(card, set_)):
            (partial / MARKER).write_text(MARKER_TEXT, encoding="utf-8")  # beside the tasks, so no hash covers it
        (partial / "tasks.jsonl").write_text(_lines(built), encoding="utf-8")  # for the scorer; beside the tasks, never in one
        (partial / "fingerprint.json").write_text(json.dumps(print_.model_dump(mode="json"), indent=1) + "\n", encoding="utf-8")
    except ValueError as e:  # ours, or a link in the set
        shutil.rmtree(partial, ignore_errors=True)
        raise Refused(str(e)) from None
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    shutil.rmtree(out, ignore_errors=True)
    partial.rename(out)
    return print_


def _lines(built: list[BuiltTask]) -> str:
    """Each task as one line of JSON. What a task carries for the score must come back from it as it was, since a run is
    scored in another process than the build."""
    out = []
    for t in built:
        if not _plain(t.about):
            raise Refused("what the score must know about a task (`about`) may hold only text, numbers, lists and tables with text as keys")
        out.append(json.dumps(t.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return "".join(out)


def _plain(x) -> bool:
    if isinstance(x, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in x.items())
    return all(map(_plain, x)) if isinstance(x, (list, tuple)) else x is None or type(x) in (str, int, float, bool)


def _stop(found: Problems, task: str = "") -> None:
    problems = [f"{rule}: {p}" for rule, ps in found.items() for p in ps]
    if problems:
        raise Refused((f"{task}: " if task else "") + "; ".join(problems[:5]))


def fingerprint(folder: Path, card: Card, set_: str, maker: TaskBuilder, out: Path, built: list[BuiltTask]) -> promises.Fingerprint:
    versions, name = {d.name: d.version for d in needed(card, set_)}, f"{maker.name}/{maker.version}"
    return promises.Fingerprint(benchmark=card.name, set=set_, version=card.version, builder=name, data=versions, medomni=medomni.__version__,
                              tasks=len(built), recipe=promises.recipe_hash(folder, name, versions), sha256=hash_of(out, built))


def hash_of(out: Path, built: list[BuiltTask]) -> str:
    """The hash of a built set: its tasks, what they share, and what each task carries for the score."""
    return promises.of([p for p in (out / "tasks", out / "shared") if p.is_dir()], built)
