from medomni.core.protocol import Score, Scorer


class Accuracy(Scorer):
    def score(self, results):
        return Score(value=100 * sum(r.reward for r in results) / len(results))
