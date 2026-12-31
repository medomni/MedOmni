"""The official score of one run: the authors' scorer, and the Core's rule on what a score may name."""
from __future__ import annotations

from medomni.core.protocol import Result, Score, Scorer
from medomni.pipeline.checks import privacy


class Refused(ValueError):
    """There is no score, and the message says why."""


def official(scorer: Scorer, results: list[Result], *, licensed: bool, ids: tuple[str, ...] = ()) -> Score:
    """The authors' score for these results. With licensed data, a score that names a patient or a task is refused:
    a score is the one thing that leaves the machine (privacy.PLACES)."""
    score = scorer.score(results)
    found = privacy.no_ids(score.parts, ids, "parts of the score") + privacy.no_task_parts(score.parts, [r.task.name for r in results]) if licensed else []
    if found:
        raise Refused(f"{privacy.PLACES}: " + "; ".join(found))
    return score
