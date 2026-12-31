"""MedAgentsBench's score: the accuracy on each source dataset, averaged over nine of the ten."""
from collections import defaultdict

from medomni.core.protocol import Score, Scorer

from .builder import SOURCES

AVERAGED = SOURCES[:-1]  # the authors leave AfriMedQA out of their average


class MedAgentsBench(Scorer):
    def score(self, results):
        right = defaultdict(list)
        for r in results:
            right[r.task.about["source"]].append(r.reward == 1)
        parts = {s: sum(x) / len(x) * 100 for s, x in right.items()}
        missing = [s for s in AVERAGED if s not in parts]
        if missing:
            return Score(value=None, parts=parts, no_value=f"no average without {', '.join(missing)}")
        return Score(value=sum(parts[s] for s in AVERAGED) / len(AVERAGED), parts=parts)
