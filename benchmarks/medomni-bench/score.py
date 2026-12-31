"""MedOmni-Bench's score: one per question and target, as in 0.3. The answers are compared here, never inside a task."""
from collections import defaultdict

from medomni.core.protocol import Score, Scorer
from medomni.pipeline.evaluate.runs import submission_of
from medomni.pipeline.evaluate.scoring import score_targets


class MedOmniBench(Scorer):
    def score(self, results):
        questions = defaultdict(list)
        for r in results:
            questions[r.task.about["question"]].append(r)
        parts = {f"{q}/{target}": v["value"] for q, rs in sorted(questions.items()) for target, v in one(rs).items()}
        return Score(value=None, parts=parts, no_value="MedOmni-Bench has a score for each question, and no overall number")


def one(results):
    """The scores of one question. An agent that gave no answer counts as a guess, as 0.3 does."""
    metrics, right, said = {}, defaultdict(dict), {}
    for r in results:
        for target, a in r.task.about["right"].items():
            if a["value"] != "":
                metrics[target], right[target][r.task.name] = a["metric"], float(a["value"])
        said[r.task.name] = submission_of(r.folder) or {}  # none, or one that can't be read
    return score_targets(metrics, right, said, failed={t for t, x in said.items() if not x}).values
