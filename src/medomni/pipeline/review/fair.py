"""Is the scorer fair? It scores agents without a model, and the Core says what their scores must look like."""
from __future__ import annotations

import inspect
import os
import re
import shutil
import sys
from pathlib import Path

from medomni.core.protocol import BuiltTask, Result, Score, Scorer
from medomni.pipeline.review import fair_score
from medomni.pipeline.evaluate import harbor


def problems(scorer: Scorer, tasks: dict[Path, BuiltTask], out: Path, better: str = "higher", ids: tuple[str, ...] = ()) -> list[str]:
    """What is unfair about this scorer on these tasks.

    Two runs in Harbor: every right answer, and every wrong one (or no answer, for tasks without a solution/wrong.sh).
    The other three agents are made from the right one, task by task. `ids` say what a patient's id looks like.
    """
    second = "wrong" if all((p / "solution/wrong.sh").is_file() for p in tasks) else "nop"
    try:
        right, wrong = harbor.run(tasks, "oracle", out / "1"), harbor.run(tasks, second, out / "2")  # names that tell a scorer nothing
    except harbor.RunError as e:
        return [f"not decided: {e}"]
    gave_up, broken = [_gave_up(r, out / "3") for r in right], [_broken(r, out / "4") for r in right]
    half = [r if n % 2 else g for n, (r, g) in enumerate(zip(right, gave_up))]
    agents = {"right": right, "wrong": wrong, "broken": broken, "half": half, "none": gave_up}
    found = {agent: _score(scorer, results) for agent, results in agents.items()}
    stopped = [f"the scorer stopped on the agent '{a}': {type(s).__name__}" if isinstance(s, Exception) else f"on the agent '{a}', {s}" for a, s in found.items() if not isinstance(s, Score)]
    scores = {a: s for a, s in found.items() if isinstance(s, Score)}
    if "right" not in scores:
        return stopped
    named = [k for s in scores.values() for k in s.parts if any(re.search(i, k) for i in ids)]
    return [*stopped, *(fair_score.problems(scores, better) if not stopped else []), *steady(scorer, scores["right"], right, {"wrong": wrong, "unfinished": gave_up, "malformed": broken}, better),
            *(["a part of the score is named like a patient's id"] if named else [])]


def steady(scorer: Scorer, best: Score, right: list[Result], others: dict[str, list[Result]], better: str = "higher") -> list[str]:
    """What a fair score keeps besides the rank of the agents: the order of the tasks doesn't count, and every task
    does. So one answer that is wrong, unfinished or malformed among right ones changes the score, and never raises it."""
    out = [] if _score(scorer, right[::-1]) == best else ["the score depends on the order of the tasks"]
    some = sorted({*range(0, len(right), max(1, len(right) // 10)), len(right) - 1})  # ten tasks across the set, and the last
    for kind, results in others.items():
        ones = [_score(scorer, [*right[:n], results[n], *right[n + 1:]]) for n in some]
        values = [one.value for one in ones if isinstance(one, Score) and one.value is not None]
        if best.value is not None and any(v > best.value if better == "higher" else v < best.value for v in values):
            out.append(f"one {kind} answer raises the score")
        same = sum(one == best for one in ones)
        if same:
            out.append(f"{same} of {len(some)} tasks that were tried don't count: one {kind} answer there changes nothing")
    return out


def _gave_up(right: Result, out: Path) -> Result:
    """The same task, not finished: a folder of its own with nothing in it, as a run that ran out of time leaves."""
    folder = out / right.folder.name
    folder.mkdir(parents=True, exist_ok=True)
    return Result(task=right.task, finished=False, folder=folder)


def _broken(right: Result, out: Path) -> Result:
    """The same task, finished with an answer in a wrong form: every file the agent left holds words that are no
    answer, and every reward is 0."""
    folder = out / right.folder.name
    shutil.copytree(right.folder, folder, dirs_exist_ok=True)
    for file in [f for f in (folder / "artifacts").rglob("*") if f.is_file()] if (folder / "artifacts").is_dir() else []:
        file.write_text("this is not an answer\n", encoding="utf-8")
    return Result(task=right.task, finished=True, rewards={k: 0.0 for k in right.rewards}, folder=folder)


class _Watched(dict):
    """The environment of this machine, which notes every variable that the scorer's own code asks for. A score must
    not depend on the machine: not on a key, and not on the name of the model that is tested."""

    def __init__(self, real, own: Path):
        super().__init__(real)
        self.own, self.asked = str(own), set()

    def _note(self, name) -> None:
        frame = sys._getframe(2)
        if frame.f_code.co_filename.startswith(self.own) or (frame.f_back and frame.f_back.f_code.co_filename.startswith(self.own)):  # os.getenv stands between
            self.asked.add(str(name))

    def __contains__(self, name) -> bool:
        self._note(name)
        return super().__contains__(name)

    def __getitem__(self, name):
        self._note(name)
        return super().__getitem__(name)

    def get(self, name, default=None):
        self._note(name)
        return super().get(name, default)


def _score(scorer: Scorer, results: list[Result]) -> Score | Exception | str:
    """The score, how the scorer stopped, or why its score can't be trusted: it must come out the same a second time,
    and the scorer must not read the environment. The words of an error may quote the data, so only its kind is kept."""
    real, found = os.environ, []
    watched = os.environ = _Watched(real, Path(inspect.getfile(type(scorer))).parent)  # type: ignore[assignment]
    try:
        for _ in range(2):
            score = scorer.score(results)
            if not isinstance(score, Score):
                return TypeError(f"it gave a {type(score).__name__}, not a Score")
            found.append(score)
    except Exception as e:
        return e
    finally:
        os.environ = real
    if watched.asked:
        return f"the scorer reads the environment of the machine: {', '.join(sorted(watched.asked))}"
    return found[0] if found[0] == found[1] else "the same results give another score the second time"
