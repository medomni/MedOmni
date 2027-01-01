"""`medomni bench score` and `check` on a set that `medomni bench build` made: the authors' official score, or a reason there is none.

The score comes from the `score.py` that the build put beside the tasks: of a benchmark in the Core's form, its Scorer; of
an adapter, a script run as its own program. The benchmark's own folder is not opened.
A run is never scored when a task failed on our side: the number would be read as the agent's.
"""
from __future__ import annotations

import sys
import tempfile
from collections import Counter
from pathlib import Path

from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load, load_lines
from medomni.pipeline.evaluate import score as scoring
from medomni.pipeline.evaluate.protocol.spec import (Built, BuiltFolder, OfficialScore, Result, Run, RunFolder, Score,
                                                     write_json)

from . import ProtocolError, built, recipes, start
from .run import FIXED, run, runs_of


def score_run(task_set: BuiltFolder, folder: RunFolder, ws=None) -> Score:
    card, ran, rows = load(task_set.card, Built), load(folder.card, Run), load_lines(folder.results, Result)
    failed = Counter(r.why for r in rows if r.status == "failed")
    refused, official = "", None
    if ran.tasks_sha256 != card.tasks_sha256:
        refused = "the set was built again with other tasks after this run"
    elif failed:
        refused = f"{sum(failed.values())} of {len(rows)} atom tasks failed on our side (" + ", ".join(f"{n} {w}" for w, n in failed.items()) + ")"
    elif card.protocol == recipes.PROTOCOL:
        try:
            official = recipes.official(card, task_set, folder, rows, ws or workspace.load(), ran.arm)
        except scoring.Refused as e:
            refused = str(e)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "score.json"
            start(task_set.score / "score.py", "--run", folder.root, "--out", out, what=f"{ran.set}: scoring")
            official = load(out, OfficialScore)
    record = Score(protocol=card.protocol, set=ran.set, agent=ran.agent, measure=card.measure, better=card.better,
                   refused=refused, **(official.model_dump() if official else {"value": None}), tasks=len(rows), adapter=card.adapter,
                   medomni=card.medomni, harbor=ran.harbor, data=card.data, tasks_sha256=ran.tasks_sha256,
                   recipe=card.recipe, dummy=card.dummy, arm=ran.arm, judge=ran.judge)
    write_json(folder.score, record)
    return record


def _table(rows: list[Score], stream) -> None:
    for s in rows:
        arm, label = f"{s.arm}  " if s.arm else "", "  dummy test" if s.dummy else ""
        print(f"{s.set}  {s.agent:<16} {arm}" + (f"refused: {s.refused}" if s.refused else f"no score: {s.undefined}" if s.undefined
                                                      else f"{s.value:g}  {s.measure}") + label, file=stream)
        if s.undefined and s.parts:  # a benchmark that has no overall number shows the numbers it has
            for name, value in s.parts.items():
                print(f"    {name}  " + ("no value" if value is None else f"{value:g}"), file=stream)


def score(ref: str, agent: str | None = None, ws=None, stream=None) -> int:
    stream = stream or sys.stdout
    ws = ws or workspace.load()
    found = runs_of(ws, ref, agent)
    if not found:
        print(f"no runs of {ref}{f' by {agent}' if agent else ''} under {ws.runs}", file=stream)
        return 1
    _table([score_run(built(ws, ref), f, ws) for f in found], stream)
    return 0


def check(ref: str, jobs: int | None = None, ws=None, stream=None) -> int:
    """Run the fixed agents, under each arm. The right answers must score better than any other, each must earn something, and
    no task may fail on our side. A task where no answer is right too is the authors' choice: it is named, and the check
    passes. A benchmark in the Core's form is first checked against the eight rules."""
    stream = stream or sys.stdout
    ws = ws or workspace.load()
    task_set, folder = built(ws, ref), recipes.find(ref)
    if folder is not None and not recipes.rules(ref, folder, ws, stream):
        return 1
    if not task_set.card.is_file():
        raise ProtocolError(f"{ref} is not built yet: medomni bench build --set {ref}")
    if not task_set.tasks_file.is_file():
        return 0 if _fixed(ref, task_set, FIXED, None, jobs, ws, stream) else 1
    return 0 if all([_fixed(ref, task_set, _agents(ref, task_set, arm, stream), arm, jobs, ws, stream) for arm in recipes.arms(task_set)]) else 1


def _agents(ref: str, task_set: BuiltFolder, arm: str | None, stream) -> list[str]:
    """The fixed agents this set can play. An author gives the wrong and the broken answer, or leaves them out."""
    tasks = task_set.folders(arm)
    missing = [a for a in ("wrong", "broken") if not all((t / "solution" / f"{a}.sh").is_file() for t in tasks)]
    if not all((t / "solution/solve.sh").is_file() for t in tasks):
        raise ProtocolError(f"{ref}: a task has no solution/solve.sh, so nobody can play the agent that is always right")
    if missing:
        print(f"{ref}: not every task has solution/{' and solution/'.join(f'{a}.sh' for a in missing)}, so not checked: {', '.join(missing)}", file=stream)
    return [a for a in FIXED if a not in missing]


def _fixed(ref: str, task_set: BuiltFolder, agents, arm: str | None, jobs, ws, stream) -> bool:
    ran = {a: run(ref, a, jobs, ws, stream, *([arm] if arm else ())) for a in agents}
    got = {a: score_run(task_set, folder, ws) for a, folder in ran.items()}
    _table(list(got.values()), stream)
    sign = -1 if got["oracle"].better == "lower" else 1
    best = got["oracle"].value
    if best is None and got["oracle"].parts:  # no overall number: nobody says which way each part goes, so they must differ
        good = not got["oracle"].refused and all(not s.refused and s.parts != got["oracle"].parts for a, s in got.items() if a != "oracle")
    else:
        good = best is not None and all(not s.refused and (s.value is None or sign * best > sign * s.value)
                                        for a, s in got.items() if a != "oracle")
    # a whole set can score well enough while some of its tasks can't be answered at all
    reward = {a: {r.task: (r.rewards or {}).get("reward", 0) for r in load_lines(ran[a].results, Result)} for a in ("oracle", "nop")}
    if not any(got[a].refused for a in reward):
        silent = {t for t, r in reward["oracle"].items() if r == reward["nop"][t] > 0}
        dead = {t for t, r in reward["oracle"].items() if r <= reward["nop"][t]} - silent
        for tasks, what in ((dead, "the right answer earns nothing, or less than no answer,"), (silent, "no answer is right too (allowed)")):
            if tasks:
                print(f"{ref}: {what} on {len(tasks)} of {len(reward['oracle'])} atom tasks: " + ", ".join(sorted(tasks)[:10])
                      + (", ..." if len(tasks) > 10 else ""), file=stream)
        good = good and not dead
    print(f"{ref}: " + ("the fixed agents score as expected" if good else "the fixed agents do NOT score as expected"), file=stream)
    return good
