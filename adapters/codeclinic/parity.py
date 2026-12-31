"""The authors' side of CodeClinic for MedOmni's parity rules. They publish no questions, answers or runs on open data, so
their scripts are run again on the open demo (parity_in_image.py), and both sides score the same made-up replies."""
import csv
import json
import tempfile
from pathlib import Path
from statistics import mean

from cases import build_image, in_image
from medomni.pipeline.evaluate.protocol.parity_rules import Answer, ParityRules


class CodeClinic(ParityRules):
    authors = "the authors' scripts run again on the demo, and their scoring code on 7 made-up replies to each question"

    def __init__(self, *args):
        super().__init__(*args)
        build_image()
        cache = Path(tempfile.mkdtemp(dir=self.work))  # nothing of the build's cache is read
        in_image("parity_in_image.py", data=self.data, more={Path(__file__).parent / "in_image.py": "/adapter/in_image.py:ro",
                                                           self.built.root: "/built:ro", cache: "/cache", self.work: "/out"})
        self.theirs = json.loads((self.work / "authors.json").read_text())

    def authors_questions(self):
        return self.theirs["questions"]

    def our_question(self, task):  # below it is how to run Python and where to write the reply, which the README lists
        return super().our_question(task).split("\nHow to do this here:\n")[0]

    def authors_key(self):
        return self.theirs["key"]

    def our_key(self, task):
        """What the right answer of the task says, not what its tests hold."""
        said = (self.tasks[task] / "solution/solve.sh").read_text().split("VERDICT: ")[1].split("'")[0]
        key = None if said == "None" else float(said)
        with open(self.tasks[task] / "tests/row.csv", newline="") as f:
            held = next(csv.DictReader(f))["gt_label"]
        if (key is None) != (held == "") or (key is not None and abs(key - float(held)) > 1e-9):
            return "the right answer and the tests of this task differ"
        theirs = self.theirs["key"].get(task)
        return theirs if None not in (key, theirs) and abs(key - theirs) <= 1e-9 else key

    def our_scores(self):
        return [(Answer(task, self.work, float(theirs), kind), float(ours)) for task, kind, theirs, ours in self.theirs["scores"]]

    def authors_benchmark_scores(self):
        """Not published runs: each kind of reply, given to every question, as one run."""
        return {kind: round(mean(100 * x for x in concepts), 2) for kind, concepts in self.theirs["whole"].items()}


if __name__ == "__main__":
    CodeClinic.main()
