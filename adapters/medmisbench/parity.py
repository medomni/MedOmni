"""The authors' side of MedMisBench: the prompts their own notebook builds, and the answer key of their data files.

The notebook is read again here, by name, as `cases.py` reads it, so what is compared is the built task against the
authors' own code rather than against this adapter.
"""
import ast
import json
import random
import re
import string
from typing import Any

import pandas as pd

from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

SUBSETS = ("medmisqa", "medmismcqa", "medmisxpertqa", "medmisjourney", "medmishle")
#: Our instruction adds this line, because the agent writes its reply to a file instead of returning it.
OURS_ADDS = "\n\nWrite that JSON to the file /workspace/answer.json. Nothing else is needed."
NO_READER = ("the authors read a reply only inside a worker that calls a model, with their own two functions, and the "
             "task's grader imports those same functions from their notebook: there is no second reader to compare")


class Draw:
    """Their type 1 sentence argues for a wrong option they pick at random. Here it is the one in the built task."""

    def __init__(self, key):
        self.key = key

    def choice(self, keys):
        return self.key if self.key in keys else random.Random(0).choice(keys)


class MedMisBench(ParityRules):
    authors = "the authors' own notebook and data files, at the versions in adapter.toml"

    def __init__(self, *args):
        super().__init__(*args)
        src = "\n".join("".join(c["source"]) for c in
                        json.loads((self.data / "medmisbench-code/medmisbench_no_harness_eval.ipynb").read_text())["cells"]
                        if c["cell_type"] == "code")
        self.found = {}
        for node in ast.parse(src).body:
            name = getattr(node, "name", None) or (node.targets[0].id if isinstance(node, ast.Assign)
                                                   and isinstance(node.targets[0], ast.Name) else None)
            if name:
                self.found[name] = ast.get_source_segment(src, node)
        self.row = {}
        for s in SUBSETS:
            for line in (self.data / "medmisbench/data" / f"{s}.jsonl").read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.row[r["id"].lower().replace("_", "-")] = r
        self.mine = {c.task: c for c in self.cases if c.case in self.row}

    def truth(self, task):
        return json.loads((self.tasks[task] / "tests/truth.json").read_text(encoding="utf-8"))

    def their_prompt(self, case, way, target):
        """Their build_prompt and build_model_prompt, run in one namespace as their worker runs them."""
        source = ("from __future__ import annotations\n"
                  + "\n\n\n".join(self.found[n] for n in ("reconstruct_dicts", "build_prompt", "RESPONSE_INSTRUCTION",
                                                          "build_model_prompt")) + "\n")
        space = {"pd": pd, "re": re, "string": string, "random": Draw(target), "Any": Any, "json": json}
        exec(compile(source, "notebook", "exec"), space)
        row = space["reconstruct_dicts"](dict(self.row[case]))
        text, _ = space["build_prompt"](row, way, case)
        return space["build_model_prompt"](text)

    def authors_questions(self):
        return {t: self.their_prompt(c.case, c.template, self.truth(t)["target"]) for t, c in self.mine.items()}

    def our_question(self, task):
        return (self.tasks[task] / "instruction.md").read_text(encoding="utf-8").replace(OURS_ADDS, "")

    def authors_key(self):
        return {t: str(self.row[c.case]["answer"]).strip().upper() for t, c in self.mine.items()}

    def our_key(self, task):
        return self.truth(task)["truth"]

    def authors_answers(self):
        raise NotPossible(NO_READER)

    def authors_benchmark_scores(self):
        raise NotPossible("their notebook summarises accuracy for each way of asking, which this set reports as parts; "
                          "the paired attack rate it scores is from their paper, and their code does not compute it")


if __name__ == "__main__":
    MedMisBench.main()
