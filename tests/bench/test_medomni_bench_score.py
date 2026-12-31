"""MedOmni-Bench's scorer on what a run in Harbor leaves: the copy of the answers that the task's own check makes."""
from pathlib import Path

import pytest

from medomni.core.protocol import BuiltTask, Result
from medomni.pipeline import benchmarks

RIGHT = {f"p{i}": i % 2 for i in range(6)}


@pytest.fixture
def score(repo, tmp_path):
    folder = repo / "benchmarks/medomni-bench"
    scorer = benchmarks.scorer(folder)(folder, "first-run", tmp_path, tmp_path)

    def run(text) -> float:
        """The score of an agent whose answer for a patient is `text(answer)`, or None for no file."""
        results = []
        for name, answer in RIGHT.items():
            trial = tmp_path / name
            (trial / "verifier").mkdir(parents=True, exist_ok=True)
            file: Path = trial / "verifier/submission.csv"
            file.unlink(missing_ok=True)
            if text(answer) is not None:
                file.write_text(text(answer))
            task = BuiltTask(name=name, about={"question": "q@n20", "right": {"sick": {"value": str(answer), "metric": "auc"}}})
            results.append(Result(task=task, finished=True, folder=trial))
        return scorer.score(results).parts["q@n20/sick"]

    return run


def test_answers_are_read_where_the_task_leaves_them(score):
    assert score(lambda a: f"target,prediction\nsick,{a}\n") == 1.0
    assert score(lambda a: f"target,prediction\nsick,{1 - a}\n") == 0.0


@pytest.mark.parametrize("text", [None, "", "this is not an answer\n", "target,prediction\nsick,yes\n"])
def test_no_usable_answer_counts_as_a_guess(score, text):
    assert score(lambda a: text) == 0.5
