"""Benchmarks in the form of the Core: `benchmarks/<name>/` with benchmark.toml, builder.py and score.py.

A benchmark that is still only in `adapters/` runs by the older form beside this file, and so does a task set that only
its adapter has. Both forms leave the same kind of run folder, so `run`, `resume` and `score` work on either.

What a build leaves in `built/<benchmark>/<set>/`, beside tasks/ and shared/:

    benchmark.json     what was built, and from what
    fingerprint.json   what you may send to another lab, to compare
    tasks.jsonl        each task as the scorer gets it. It can hold the answers, so it is never in a task's folder
    recipe/            the recipe as it was, so that a run is scored by the recipe that made its tasks
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from medomni import __version__
from medomni.core.promises import Fingerprint
from medomni.core.protocol import BuiltTask, Card, Result
from medomni.pipeline import benchmarks, data, places, plugins, workspace
from medomni.pipeline.checks import policy, privacy
from medomni.pipeline.contracts.base import load, load_lines
from medomni.pipeline.evaluate import score as scoring
from medomni.pipeline.evaluate.protocol.spec import Built, BuiltFolder, Judge, OfficialScore, RunFolder, write_json
from medomni.pipeline.evaluate.protocol.spec import Result as Row
from medomni.pipeline.families.dummy.datasets import is_dummy

from . import ProtocolError, adapters, built, judge, split

PROTOCOL = 2
MADE_UP = "made-up"  # the name of a set on invented cases, in every benchmark. Its scores are a dummy test


def find(ref: str) -> Path | None:
    """The folder of this benchmark, if it is in the Core's form. None: its 0.3 task sets or its adapter runs it."""
    benchmark, set_ = split(ref)
    if not benchmark or Path(benchmark).name != benchmark:
        return None
    try:
        folder = places.find("benchmarks", benchmark)
        if folder is None or not (folder / "benchmark.toml").is_file() or (folder / "benchmark.yaml").is_file():
            return None
        return folder if set_ in benchmarks.card(folder).sets or benchmark not in adapters() else None
    except ValueError as e:
        raise ProtocolError(str(e)) from None


def _card(folder: Path, set_: str) -> Card:
    try:
        card = benchmarks.card(folder)
    except ValueError as e:
        raise ProtocolError(str(e)) from None
    if set_ not in card.sets:
        raise ProtocolError(f"{card.name} has no task set '{set_}' (it has: {', '.join(sorted(card.sets))})")
    return card


def _construct():
    return plugins.resolve(plugins.BUILDERS).pieces["recipe"].load()


@contextmanager
def copies(card: Card, set_: str, ws, stream) -> Iterator[Path]:
    """A folder with each dataset the set needs: your connected copy, or open files that MedOmni fetches."""
    found, problems = {}, []
    for need in privacy.named(card, set_):
        mine = ws.datasets.get(need.name)
        if mine is not None and mine.version == need.version:
            found[need.name] = Path(mine.path)
        elif need.downloads:
            to = workspace.data_path(ws) / need.name / need.version
            if not data.fetched(need, to):
                print(f"{need.name}: downloading {len(need.downloads)} files", file=stream, flush=True)
                to.mkdir(parents=True, exist_ok=True)
                try:
                    data.fetch(need, to)
                except ValueError as e:
                    raise ProtocolError(str(e)) from None
            found[need.name] = to
        elif mine is not None:
            problems.append(f"{need.name}: {card.name} needs version {need.version}, and your copy is connected "
                            f"{'as ' + mine.version if mine.version else 'without a version'}. Another version gives other tasks")
        else:
            problems.append(f"{need.name} {need.version} is not connected. {need.get}")
    if problems:
        raise ProtocolError(f"{card.name} can't be built yet:\n  " + "\n  ".join(problems) +
                            "\n  Connect a copy: medomni bench data connect <name> --version <version> --path <folder>")
    with tempfile.TemporaryDirectory(prefix="medomni-copies-") as tmp:
        for name, path in found.items():
            (Path(tmp) / name).symlink_to(path.resolve(), target_is_directory=True)
        yield Path(tmp)


def _judge(card: Card, set_: str) -> Judge | None:
    by = card.judge if card.judge and (not card.judge.sets or set_ in card.judge.sets) else None
    return Judge(**by.model_dump()) if by else None


def _cache(ws, ref: str) -> Path:
    """What a builder keeps between builds. Deleting it only costs time."""
    cache = built(ws, ref).root.parent / ".recipe-cache"
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def build(ref: str, folder: Path, ws=None, stream=None) -> BuiltFolder:
    stream = stream or sys.stdout
    os.umask(0o077)  # built tasks hold licensed data
    ws = ws or workspace.ensure()
    set_ = split(ref)[1]
    card = _card(folder, set_)
    by = _judge(card, set_)
    host = judge.host(by) if by else ""
    final, cache = built(ws, ref), _cache(ws, ref)
    with copies(card, set_, ws, stream) as here, tempfile.TemporaryDirectory(prefix=f".{set_}-", dir=final.root.parent) as tmp:
        print(f"{ref}: building {card.sets[set_].tasks} tasks", file=stream, flush=True)
        out = BuiltFolder(Path(tmp) / set_)
        try:
            made = _construct().build(folder, set_, here, cache, out.root, host)
        except ValueError as e:  # a rule that stopped it, in our words
            raise ProtocolError(f"{ref} was not built: {e}") from None
        needs = privacy.named(card, set_)
        licensed = tuple(d.name for d in needs if privacy.licensed(benchmarks.policy(data.package(d.name)), data.fetched(d, here / d.name)))
        dummy = set_ == MADE_UP or any(is_dummy(here / d.name) for d in needs)
        shutil.copytree(folder, out.recipe, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        write_json(out.card, Built(protocol=PROTOCOL, benchmark=card.name, set=set_, adapter=card.version, medomni=__version__,
                                   measure=card.measure, better=card.better, data=made.data, licensed=licensed, judge=by, judge_host=host,
                                   tasks=made.tasks, tasks_sha256=made.sha256, recipe=made.recipe, dummy=dummy))
        old = Path(tmp) / "old"
        if final.root.exists():
            final.root.rename(old)
        out.root.rename(final.root)
    print(f"{ref}: {made.tasks} tasks in {final.root}" + (" (dummy test)" if dummy else ""), file=stream)
    print(f"{ref}: fingerprint {made.sha256[:16]}, recipe {made.recipe.removeprefix('rcp1:')[:16]}", file=stream)
    return final


def rules(ref: str, folder: Path, ws, stream) -> bool:
    """The eight rules of the Core, on tasks built again for this. It prints each problem, and calls no model."""
    set_ = split(ref)[1]
    card = _card(folder, set_)
    by = _judge(card, set_)
    with copies(card, set_, ws, stream) as here:
        report = _construct().check(folder, set_, here, judge=judge.host(by) if by else "", cache=_cache(ws, ref))
    for rule, problems in report.items():
        for p in problems:
            print(f"{ref}  {rule}: {p}", file=stream)
    for c in report.conditions:
        print(f"condition: {c}", file=stream)
    print(f"{ref}: " + (f"the eight rules pass on {report.tasks} tasks" if report.passed else "the eight rules do NOT pass"), file=stream, flush=True)
    return report.passed


def tasks(task_set: BuiltFolder) -> list[BuiltTask]:
    return load_lines(task_set.tasks_file, BuiltTask)


def arms(task_set: BuiltFolder) -> list[str | None]:
    """The arms this set was built under, in order. A set without arms has one: None."""
    return list(dict.fromkeys(t.arm for t in tasks(task_set)))


def official(card: Built, task_set: BuiltFolder, run: RunFolder, rows: list[Row], ws, arm: str | None) -> OfficialScore:
    """The score of the recipe that built these tasks."""
    by_name = {t.name: t for t in tasks(task_set) if t.arm == arm}
    results = [Result(task=by_name[r.task], finished=r.status == "graded", rewards=r.rewards or {}, folder=run.root / r.trial) for r in rows]
    recipe = benchmarks.card(task_set.recipe)
    ids = tuple(i for d in privacy.named(recipe, card.set) for i in policy.ids(benchmarks.policy(data.package(d.name))))
    try:
        with copies(recipe, card.set, ws, sys.stderr) as here:
            scorer = benchmarks.scorer(task_set.recipe)(task_set.recipe, card.set, here, _cache(ws, f"{card.benchmark}/{card.set}"))
            got = scoring.official(scorer, results, licensed=bool(card.licensed), ids=ids)
    except (ProtocolError, scoring.Refused):
        raise
    except (Exception, SystemExit) as e:  # the authors' code. Its words may quote a record, so only the kind is told
        where = traceback.extract_tb(e.__traceback__)[-1]
        raise ProtocolError(f"the scorer stopped: {type(e).__name__} at {Path(where.filename).name}:{where.lineno}") from None
    return OfficialScore(value=got.value, parts=got.parts, undefined=got.no_value)


def fingerprint(task_set: BuiltFolder) -> Fingerprint:
    return load(task_set.root / "fingerprint.json", Fingerprint)


def data_names() -> set[str]:
    """Every dataset that a benchmark's card names, so that a copy of it can be connected."""
    found = set()
    for root in places.roots():
        for file in sorted((root / "benchmarks").glob("*/benchmark.toml")):
            try:
                found |= {d.name for d in benchmarks.card(file.parent).data}
            except ValueError:
                continue  # a broken card is reported when its benchmark is built
    return found
