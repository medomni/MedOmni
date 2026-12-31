"""The parity rules: the same for every benchmark.

`ParityRules` holds them. An adapter that has something of the authors' to compare with gives a descendant in its
`parity.py`, which says where the authors' questions, answer key and scores are, and may change a rule where its
benchmark needs that. Whatever a descendant does not give ends as "not possible", never as a pass.

    class Toy(ParityRules):
        def authors_questions(self):
            return {"age-p1": "How old is P1?"}

    if __name__ == "__main__":
        Toy.main()
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from medomni.pipeline.contracts.base import load_lines
from medomni.pipeline.evaluate.protocol.spec import (BuiltFolder, Case, Compared, Comparison, OfficialScore, Result,
                                                     RunFolder, write_json, write_lines)


class NotPossible(Exception):
    """Why one comparison can't be made."""


@dataclass
class Answer:
    """One answer the authors' side has scored."""

    task: str
    files: Path  # a folder laid out as the task's tests find it, such as workspace/answer.json
    theirs: float  # the task score the authors' side gave it
    run: str = ""  # the published run it is from


class ParityRules:
    #: What the authors' side is, for the report.
    authors = "the authors' version"
    #: How many answers are scored at once.
    jobs = 8

    def __init__(self, data: Path, built: Path, cache: Path, work: Path):
        self.data, self.built, self.cache, self.work = Path(data), BuiltFolder(built), Path(cache), Path(work)
        self.cases = load_lines(self.built.cases, Case)
        self.tasks = {c.task: self.built.tasks / c.task for c in self.cases}
        self._scores: list[tuple[Answer, float | None]] | None = None

    # ---- what a descendant gives -------------------------------------------------------------------------------------
    def authors_questions(self) -> dict[str, str]:
        """Atom task -> the authors' own text. It may leave out tasks they say nothing about."""
        raise NotPossible("the adapter gives none of the authors' questions")

    def authors_key(self) -> dict[str, Any]:
        """Atom task -> the authors' right answer, or what is known of it, such as its number of rows."""
        raise NotPossible("the adapter gives nothing of the authors' answer key")

    def authors_answers(self) -> Iterable[Answer]:
        """Answers the authors' side has scored: from its published runs, or given to its scoring code now."""
        raise NotPossible("the adapter gives no answers that the authors' side has scored")

    def authors_benchmark_scores(self) -> dict[str, float]:
        """Published run -> its official score. Its answers must be in `authors_answers`, one for each task of the set."""
        raise NotPossible("the adapter gives no published run")

    # ---- what a descendant may change --------------------------------------------------------------------------------
    def our_question(self, task: str) -> str:
        return (self.tasks[task] / "instruction.md").read_text(encoding="utf-8")

    def our_key(self, task: str) -> Any:
        raise NotPossible("the adapter doesn't say how to read our answer key")

    def explain(self, task: str, ours: str, theirs: str) -> str:
        """Why a question differs on purpose. Empty: no reason, and the check fails."""
        return ""

    def our_score(self, answer: Answer) -> float | None:
        """Our task score for one answer: the task's own tests, in its own image, with no network."""
        tests = self.tasks[answer.task] / "tests"
        logs = Path(tempfile.mkdtemp(dir=self.work))
        mounts = [x for p in sorted(answer.files.iterdir()) for x in ("-v", f"{p.resolve()}:/{p.name}")]
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{tests.resolve()}:/tests:ro", "-v", f"{logs}:/logs/verifier", *mounts,
                        self._images[(tests / "Dockerfile").read_text()], "bash", "/tests/test.sh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if (logs / "reward.json").is_file():
            return float(json.loads((logs / "reward.json").read_text())["reward"])
        return float((logs / "reward.txt").read_text()) if (logs / "reward.txt").is_file() else None

    def our_scores(self) -> list[tuple[Answer, float | None]]:
        """Every such answer with the task score ours gives it. None: ours gave none."""
        answers = list(self.authors_answers())
        self._images = self.images(list(dict.fromkeys(a.task for a in answers)))
        try:
            with ThreadPoolExecutor(self.jobs) as pool:
                return list(zip(answers, pool.map(self.our_score, answers)))
        finally:
            if self._images:
                subprocess.run(["docker", "rmi", *self._images.values()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def images(self, tasks: list[str]) -> dict[str, str]:
        """The images these tasks' tests need, one for each different Dockerfile."""
        images = {}
        for task in tasks:
            text = (self.tasks[task] / "tests/Dockerfile").read_text()
            if text not in images:
                images[text] = f"medomni-parity:{hashlib.sha256(text.encode()).hexdigest()[:12]}"
                subprocess.run(["docker", "build", "-q", "-t", images[text], str(self.tasks[task] / "tests")], check=True, stdout=subprocess.DEVNULL)
        return images

    # ---- the rules ---------------------------------------------------------------------------------------------------
    def questions(self) -> Comparison:
        theirs, same, why = self.authors_questions(), 0, Counter()
        theirs = {t: q for t, q in theirs.items() if t in self.tasks}
        for task, q in theirs.items():
            ours = self.our_question(task)
            if ours.strip() == q.strip():
                same += 1
            elif reason := self.explain(task, ours, q):
                why[reason] += 1
        return self._count(len(theirs), same, why)

    def answer_key(self) -> Comparison:
        theirs = {t: k for t, k in self.authors_key().items() if t in self.tasks}
        return self._count(len(theirs), sum(self.our_key(t) == k for t, k in theirs.items()))

    def task_scores(self) -> Comparison:
        return self._count(len(self._scored()), sum(ours == a.theirs for a, ours in self._scored()))

    def benchmark_score(self) -> Comparison:
        """Each published run's answers, given our task scores, then scored as a whole by the adapter's own score.py."""
        published, runs = self.authors_benchmark_scores(), defaultdict(dict)
        for a, ours in self._scored():
            runs[a.run][a.task] = ours
        same = 0
        for name, theirs in published.items():
            if set(runs[name]) != set(self.tasks):
                raise NotPossible(f"the published run {name} doesn't answer every task of the set")
            folder = RunFolder(Path(tempfile.mkdtemp(dir=self.work)))
            write_lines(folder.results, [Result(task=c.task, template=c.template, case=c.case, status="failed" if runs[name][c.task] is None else "graded",
                                                rewards=None if runs[name][c.task] is None else {"reward": runs[name][c.task]}) for c in self.cases])
            same += self._official(folder).value == theirs
        return self._count(len(published), same)

    def compare(self) -> Compared:
        found = {}
        for rule in ("questions", "answer_key", "task_scores", "benchmark_score"):
            try:
                found[rule] = getattr(self, rule)()
            except NotPossible as e:
                found[rule] = Comparison(not_possible=str(e))
        return Compared(**found)

    # ---- shared ------------------------------------------------------------------------------------------------------
    def _scored(self):
        if self._scores is None:
            self._scores = self.our_scores()
        return self._scores

    def _official(self, folder: RunFolder) -> OfficialScore:
        from medomni.pipeline.evaluate.protocol import start
        from medomni.pipeline.contracts.base import load

        start(self.built.score / "score.py", "--run", folder.root, "--out", folder.score, what="scoring a published run")
        return load(folder.score, OfficialScore)

    def _count(self, compared: int, same: int, explained=None) -> Comparison:
        if not compared:
            raise NotPossible(f"{self.authors} has nothing for the tasks of this set")
        return Comparison(against=self.authors, compared=compared, same=same, explained=dict(explained or {}))

    @classmethod
    def main(cls) -> None:
        """Start the rules as the program MedOmni runs."""
        ap = argparse.ArgumentParser()
        for arg in ("--data", "--built", "--out", "--cache"):
            ap.add_argument(arg, type=Path)
        a = ap.parse_args()
        work = Path(tempfile.mkdtemp(dir=a.out.resolve().parent))  # it can hold answers with patient data
        try:
            write_json(a.out, cls(a.data, a.built, a.cache, work).compare())
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":  # an adapter with no parity.py gets the rules as they are
    ParityRules.main()
