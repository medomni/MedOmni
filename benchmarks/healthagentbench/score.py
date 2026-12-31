"""The authors' headline: the share of tasks passed. Their grader gives each task 1.0 or 0.0."""
from medomni.core.protocol import Score, Scorer


class Passed(Scorer):
    def score(self, results):
        kinds = {"plain": [], "hard": []}
        for r in results:
            kinds[r.task.about["template"]].append(r)
        return Score(value=rate(results), parts={**{k: rate(v) for k, v in kinds.items()}, "tasks": len(results)})


def rate(results):  # an agent that ran out of time has not passed
    return round(100 * sum(r.reward >= 1.0 for r in results) / len(results), 2) if results else 0.0
