"""MedOmni 0.3's builder, `medomni-v1`: patients chosen by rules. MedOmni-Bench uses it, and any other benchmark can.

Its rules, its steps and its checks stay as they are in 0.3. This class only gives it the builder's interface of the
Core. What it reads from the recipe, its data rules, needs no Python:

    sets/<set>.yaml                        which questions and which arms
    template.yaml, cohorts/<cohort>.yaml   the question, and who is in and when it is asked
    labels.yaml, evidence.yaml             what is right, and what the agent may see
"""
from __future__ import annotations

import csv
import json
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from types import SimpleNamespace

from medomni.core.protocol import BuiltTask, TaskBuilder
from medomni.pipeline.contracts import TaskSet, load
from medomni.pipeline.tasks import layout
from medomni.pipeline.construct.build import build as engine


class MedOmniV1(TaskBuilder):
    name, version = "medomni-v1", "1"

    def build(self, out: Path) -> Iterable[BuiltTask]:
        wanted = load(self.recipe / f"sets/{self.set}.yaml", TaskSet)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            engine([e.task for e in wanted.tasks], list(wanted.arms), ws=self._workspace(Path(tmp)))
            tree = layout.tree(SimpleNamespace(tasks=tmp))
            for entry in wanted.tasks:
                about, right = layout.read_json(tree, entry.task, "content.json"), defaultdict(dict)
                hashes = layout.read_json(tree, entry.task, "manifest.json")["config_hash"]
                with open(layout.content_dir(tree, entry.task) / "answers.csv", newline="", encoding="utf-8") as f:
                    for row in csv.DictReader(f):
                        right[row["subject_id"]][row["target"]] = {"value": row["value"], "metric": row["metric"]}
                for key in hashes:  # "<arm>", or "<arm>/<rung>" for the modality ladder
                    arm = key.replace("/", "-")
                    for atom in about["atoms"]:
                        folder = out / "tasks" / arm / atom["atom"]
                        folder.parent.mkdir(parents=True, exist_ok=True)
                        (tree / key / atom["atom"]).rename(folder)
                        yield BuiltTask(name=atom["atom"], arm=arm, about={
                            "question": entry.task, "version": about["version"], "config": hashes[key], "right": right[atom["subject"]]})

    def _workspace(self, tasks: Path):
        """What the engine wants to know about this machine."""
        from medomni.pipeline import workspace

        mine = workspace.load()
        data = {d.name: mine.datasets[d.name].model_copy(update={"path": str(d.resolve())}) for d in self.data.iterdir()}
        return mine.model_copy(update={"tasks": str(tasks), "datasets": data, "cache": str(self.cache)})
