"""The authors' side of HealthAgentBench: their own task folders, read again from your clone.

They ship Harbor tasks, so their question is a file and their answer key is a file. Both are compared byte for byte.
"""
from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

#: Their folder name for each of our cases, under tasks/.
THEIRS = "ehr_data_quality_task_{case}{hard}"
NO_RUNS = ("the authors publish no answers of their own runs; the solution script they ship with each task is run by "
           "medomni bench check")


class HealthAgentBench(ParityRules):
    authors = "the authors' own task folders, at the commit in adapter.toml"

    def folder(self, task):
        case = next(c for c in self.cases if c.task == task)
        return (self.data / "healthagentbench/tasks"
                / THEIRS.format(case=case.case.replace("-", "_"), hard="_hard" if case.template == "hard" else ""))

    def authors_questions(self):
        return {t: (self.folder(t) / "instruction.md").read_text(encoding="utf-8") for t in self.tasks}

    def authors_key(self):
        """Their labels.csv: which rows are the planted errors."""
        return {t: (self.folder(t) / "tests/labels.csv").read_bytes() for t in self.tasks}

    def our_key(self, task):
        return (self.tasks[task] / "tests/labels.csv").read_bytes()

    def authors_answers(self):
        raise NotPossible(NO_RUNS)

    def authors_benchmark_scores(self):
        raise NotPossible("the authors' leaderboard reports one number over all 75 of their tasks, and this set holds 8")


if __name__ == "__main__":
    HealthAgentBench.main()
