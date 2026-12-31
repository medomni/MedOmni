"""The authors' side of RealICU-Bench: their own question prompts and their gold label files, read from the clone.

The `made-up` set is the five patients the authors published themselves, so their labels are a real answer key here.
"""
import json
import sys

from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

GOLD = "gold/labels"
#: Where their prompt stops being the question and starts describing the context the monitor serves.
CONTEXT = "## CLINICAL CONTEXT"


class RealICUBench(ParityRules):
    authors = "the authors' own prompts and gold labels, at the commit in adapter.toml"

    def __init__(self, *args):
        super().__init__(*args)
        up = self.data / "realicu-bench"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(up))
        from prompts.predictor_prompts import get_patient_status_prediction_prompt, get_recommendation_action_prompt

        self.prompt = {"status": get_patient_status_prediction_prompt().format(context=""),
                       "actions": get_recommendation_action_prompt(5, 1).replace("{context}", "")}
        self.stay_data = self.data / ("realicu-hf" if (self.data / "realicu-hf").exists() else "realicu")

    def template_of(self, task):
        return next(c.template for c in self.cases if c.task == task)

    def authors_questions(self):
        return {t: self.prompt[self.template_of(t)] for t in self.tasks}

    def explain(self, task, ours, theirs):
        """Ours says how to ask the monitor for the next window; the question itself must be theirs, word for word."""
        question = theirs.split(CONTEXT)[0].strip()
        if question and question in ours:
            return ("ours adds how the monitor hands out one window at a time, and leaves out their context section, "
                    "which the monitor serves instead; the question itself is the same words")
        return ""

    def authors_key(self):
        """Their gold label file for the stay behind each task. The text is laid out again on the way into a task,
        so what is compared is what the file says, not how it is written."""
        found = {}
        for task in self.tasks:
            theirs = self.stay_data / GOLD / self.our_labels(task).name
            if theirs.is_file():
                found[task] = json.loads(theirs.read_text(encoding="utf-8"))
        return found

    def our_labels(self, task):
        [ours] = (self.tasks[task] / "tests/labels").iterdir()
        return ours

    def our_key(self, task):
        return json.loads(self.our_labels(task).read_text(encoding="utf-8"))

    def authors_answers(self):
        raise NotPossible("their evaluator, with its text matcher, is the code the task's own grader runs; the authors "
                          "publish no answers of their own runs to score beside it")

    def authors_benchmark_scores(self):
        raise NotPossible("the authors publish no run over these stays: their dataset was still under review when this "
                          "adapter was written")


if __name__ == "__main__":
    RealICUBench.main()
