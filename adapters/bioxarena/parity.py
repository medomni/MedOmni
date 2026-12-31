"""The authors' side of BioXArena: their task descriptions, and their own grader run from the download.

The grader here is the copy `adapter.toml` fetches, in a container of its own, so a task's score is compared with the
authors' code and not with the copy inside the task.
"""
import json
import subprocess
import textwrap
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

IMAGE = "medomni/bioxarena-authors:1"
DOCKERFILE = """FROM python:3.11-slim
RUN pip install --no-cache-dir pandas==2.2.3 numpy==2.1.3 scipy==1.14.1 scikit-learn==1.5.2
"""
#: Their grade.py and their normalisation, on one answer, following their own evaluate_task: an answer their grader
#: refuses, or that leaves the measure undefined, is recorded as 0.0 and not as a failure of the run.
SCORE = textwrap.dedent("""
    import importlib.util, json, math, sys
    sys.path.insert(0, "/code")
    import pandas as pd
    meta = json.load(open("/task/meta.json"))
    spec = importlib.util.spec_from_file_location(
        "grade", f"/code/tasks/{meta['domain']}/{meta['task']}/grade.py")
    grade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grade)
    sys.path.insert(0, "/code/evaluation")
    import evaluate_llm_agents as ev
    try:
        raw = float(grade.grade(pd.read_csv("/answer/submission.csv"), pd.read_csv("/task/answers.csv")))
        if not math.isfinite(raw):
            raise ValueError(f"Grade returned a non-finite value: {raw!r}")
        got = ev.normalize_score(raw, ev.infer_metric_info(grade))
    except Exception:
        got = 0.0
    print(json.dumps(got))
""")
#: Which answer to score: the held-out truth, the mean baseline they ship, and the task's own wrong control.
ANSWERS = {"their held-out answers": "tests/answers.csv",
           "the sample submission": "environment/data/sample_submission.csv"}
PRIVATE = ("the authors keep the test labels private and score them on CodaBench; the held-out split here is ours, cut "
           "from their public training rows")


class BioXArena(ParityRules):
    authors = "the authors' own task descriptions and grader, at the version in adapter.toml"
    jobs = 3

    def __init__(self, *args):
        super().__init__(*args)
        self.code = (self.data / "bioxarena-code").resolve()
        self.public = {}
        for c in self.cases:
            meta = json.loads((self.tasks[c.task] / "tests/meta.json").read_text())
            for found in (self.data / "bioxarena-data").rglob(f"{meta['domain']}/{meta['task']}/public"):
                if (found / "description.md").is_file():
                    self.public[c.task] = found

    def authors_questions(self):
        return {t: (p / "description.md").read_text(encoding="utf-8") for t, p in self.public.items()}

    def explain(self, task, ours, theirs):
        if ours.startswith(theirs.rstrip()):
            return "ours adds, below their description, where the data is and which three files to write"
        return ""

    def authors_key(self):
        raise NotPossible(PRIVATE)

    def their_score(self, task, submission: Path) -> float:
        """Their grader, from the download, in its own container with no network."""
        mounts = {self.code: "/code", self.tasks[task] / "tests": "/task", submission.parent: "/answer"}
        done = subprocess.run(["docker", "run", "--rm", "--network", "none",
                               *(x for a, b in mounts.items() for x in ("-v", f"{Path(a).resolve()}:{b}:ro")),
                               IMAGE, "python", "-I", "-c", SCORE], check=True, capture_output=True, text=True)
        return float(json.loads(done.stdout))

    def authors_answers(self):
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, "-"], input=DOCKERFILE, text=True, check=True,
                       stdout=subprocess.DEVNULL)
        for task in self.tasks:
            for name, where in ANSWERS.items():
                files = self.work / "answers" / task / where.replace("/", "-")
                (files / "workspace").mkdir(parents=True)
                (files / "workspace/submission.csv").write_bytes((self.tasks[task] / where).read_bytes())
                yield Answer(task, files, self.their_score(task, files / "workspace/submission.csv"), name)

    def our_score(self, answer):
        """Their grader rounds to six decimals on its way out of the task, through reward.txt."""
        ours = super().our_score(answer)
        return ours if ours is None else round(ours, 6)

    def authors_benchmark_scores(self):
        raise NotPossible("the authors' leaderboard is one number over all 76 of their tasks, on the private test "
                          "labels; this set holds 3 and its held-out split is ours")


if __name__ == "__main__":
    BioXArena.main()
