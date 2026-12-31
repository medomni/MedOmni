"""The authors' Task Avg: the mean normalised score over the tasks of the set, a failed task counting 0.

That rule is theirs, from evaluate_llm_agents.py and their leaderboard. Domain Avg weighs each domain the same; with
one domain in the set the two are equal. The held-out split is ours, so these numbers are not their leaderboard's.
"""
from collections import defaultdict

from medomni.core.protocol import Score, Scorer


class TaskAvg(Scorer):
    def score(self, results):
        by_domain = defaultdict(list)
        for r in results:
            # a task that ran out of time, or whose answer the authors' grader refused, scores 0: the authors' own rule
            by_domain[r.task.about["domain"]].append(r.reward)
        means = {d: sum(v) / len(v) for d, v in sorted(by_domain.items())}
        flat = [x for v in by_domain.values() for x in v]
        return Score(value=round(100 * sum(flat) / len(flat), 2), parts={
            "domain_avg": round(100 * sum(means.values()) / len(means), 2),
            **{f"domain_{d}": round(100 * m, 2) for d, m in means.items()},
            "tasks": len(flat), "of_the_authors_76": len(flat), "holdout_is_ours": 1.0})
