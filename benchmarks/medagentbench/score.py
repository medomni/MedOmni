"""The authors' score: the share of tasks done right, in all, for looking up (query) and for acting (action)."""
from medomni.core.protocol import Score, Scorer

ACTION = {"task3", "task5", "task8", "task9", "task10"}


class SuccessRate(Scorer):
    def score(self, results):
        acting = [r for r in results if r.task.about["template"] in ACTION]
        looking = [r for r in results if r.task.about["template"] not in ACTION]
        return Score(value=rate(results), parts={"query": rate(looking), "action": rate(acting)})


def rate(results):  # an agent that runs out of time has not done the task
    return round(100 * sum(r.reward for r in results) / len(results), 2)
