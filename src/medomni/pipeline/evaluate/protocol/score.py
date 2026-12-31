"""`medomni bench score` on a set built from an adapter: the authors' official score, or a reason there is none.

The score comes from the `score.py` the build put beside the tasks, run as its own program. The adapter is not opened.
A run is never scored when a task failed on our side: the number would be read as the agent's.
"""
from __future__ import annotations

import sys
import tempfile
from collections import Counter
from pathlib import Path

from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load, load_lines
from medomni.pipeline.evaluate.protocol.spec import (Built, BuiltFolder, OfficialScore, Result, Run, RunFolder, Score,
                                                     write_json)

from . import ProtocolError, built, start
from .run import FIXED, run, runs_of


def score_run(task_set: BuiltFolder, folder: RunFolder) -> Score:
    card, ran, rows = load(task_set.card, Built), load(folder.card, Run), load_lines(folder.results, Result)
    failed = Counter(r.why for r in rows if r.status == "failed")
    refused, official = "", None
    if ran.tasks_sha256 != card.tasks_sha256:
        refused = "the set was built again with other tasks after this run"
    elif failed:
        refused = f"{sum(failed.values())} of {len(rows)} atom tasks failed on our side (" + ", ".join(f"{n} {w}" for w, n in failed.items()) + ")"
    else:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "score.json"
            start(task_set.score / "score.py", "--run", folder.root, "--out", out, what=f"{ran.set}: scoring")
            official = load(out, OfficialScore)
    record = Score(protocol=card.protocol, set=ran.set, agent=ran.agent, measure=card.measure, better=card.better,
                   refused=refused, **(official.model_dump() if official else {"value": None}), tasks=len(rows), adapter=card.adapter,
                   medomni=card.medomni, harbor=ran.harbor, data=card.data, tasks_sha256=ran.tasks_sha256, judge=ran.judge)
    write_json(folder.score, record)
    return record


def _table(rows: list[Score], stream) -> None:
    for s in rows:
        print(f"{s.set}  {s.agent:<16} " + (f"refused: {s.refused}" if s.refused else f"no score: {s.undefined}" if s.undefined
                                                else f"{s.value:g}  {s.measure}"), file=stream)


def score(ref: str, agent: str | None = None, ws=None, stream=None) -> int:
    stream = stream or sys.stdout
    ws = ws or workspace.load()
    found = runs_of(ws, ref, agent)
    if not found:
        print(f"no runs of {ref}{f' by {agent}' if agent else ''} under {ws.runs}", file=stream)
        return 1
    _table([score_run(built(ws, ref), f) for f in found], stream)
    return 0


def check(ref: str, jobs: int | None = None, ws=None, stream=None) -> int:
    """Run the four fixed agents. The right answers must score better than any other, each must earn something, and no task
    may fail on our side. A task where no answer is right too is the authors' choice: it is named, and the check passes."""
    stream = stream or sys.stdout
    ws = ws or workspace.load()
    if not built(ws, ref).card.is_file():
        raise ProtocolError(f"{ref} is not built yet: medomni bench build --set {ref}")
    ran = {a: run(ref, a, jobs, ws, stream) for a in FIXED}
    got = {a: score_run(built(ws, ref), folder) for a, folder in ran.items()}
    _table(list(got.values()), stream)
    sign = -1 if got["oracle"].better == "lower" else 1
    best = got["oracle"].value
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
    return 0 if good else 1
