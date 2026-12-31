"""The authors' side of MedHorizon: the prompt their own runner builds, their answer key, and their own scorer.

Their `benchmark.py` is imported from your clone, so the questions, the key and the scores all come from their code
rather than from this adapter's.
"""
import json
import sys

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

#: What their `score` makes of a reply, for every task: a letter, another letter, and prose their strict parser refuses.
REPLIES = ("{answer}", "{other}", "Because the instrument appears first, the answer is {answer}.")


class MedHorizon(ParityRules):
    authors = "the authors' own prompt builder, answer key and scorer, from the clone in adapter.toml"

    def __init__(self, *args):
        super().__init__(*args)
        clone = self.data / "medhorizon"
        sys.path.insert(0, str(clone / "medhorizon"))
        from benchmark import SYSTEM_PROMPT, load_benchmark, score  # their own code

        self.system, self.score_them = SYSTEM_PROMPT, score
        _, items = load_benchmark(clone / "data/medhorizon_test.jsonl")
        self.item = {f"question-q{int(i['uid']):05d}": i for i in items}
        self.mine = {t: i for t, i in self.item.items() if t in self.tasks}

    def asked(self, i):
        """The question and its options, as their runner lays them out for a model."""
        return "\n".join([i["question"], *i["options"], "Answer with the option letter only."])

    def authors_questions(self):
        return {t: self.system + "\n\n" + self.asked(i) for t, i in self.mine.items()}

    def explain(self, task, ours, theirs):
        """Ours says how to cut frames and where to write the answer. The question itself must be theirs, word for word."""
        i = self.mine[task]
        block = "\n".join([i["question"], *i["options"]])
        if block in ours and i["question"] in theirs:
            return ("ours adds how to cut frames from the video with ffmpeg and where to write the answer, and leaves "
                    "out their one-line reply format; the question and its four options are the same words")
        return ""

    def authors_key(self):
        return {t: i["answer"] for t, i in self.mine.items()}

    def our_key(self, task):
        return json.loads((self.tasks[task] / "tests/gold.json").read_text())["answer"]

    def authors_answers(self):
        """Replies their own scorer has graded, each then graded again by the task's own tests."""
        for task, i in self.mine.items():
            other = "ABCD"[("ABCD".index(i["answer"]) + 1) % 4]
            for n, shape in enumerate(REPLIES):
                said = shape.format(answer=i["answer"], other=other)
                result, _ = self.score_them([i], [{"uid": i["uid"], "prediction": said}])
                files = self.work / "answers" / task / str(n)
                (files / "answer").mkdir(parents=True)
                (files / "answer/answer.txt").write_text(said)
                yield Answer(task, files, float(result["overall"]["correct"]), f"reply {n}")

    def authors_benchmark_scores(self):
        raise NotPossible("the authors publish accuracies of their own model runs, but not the answers behind them, "
                          "and their table is over all 1,253 questions")


if __name__ == "__main__":
    MedHorizon.main()
