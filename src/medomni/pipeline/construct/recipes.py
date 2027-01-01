"""Construct, as `medomni bench` starts it: build a benchmark's folder into a task set, and check its eight rules.

Evaluate imports nothing of construct, so that a run needs no builder. It finds this piece by its name instead, in the
entry points under `medomni.builders`, as it finds the builder of a 0.3 task set.
"""
from __future__ import annotations

from medomni.pipeline.construct import check, task_set


class Recipes:
    name = "recipe"

    build = staticmethod(task_set.build)
    check = staticmethod(check.recipe)
