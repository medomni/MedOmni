"""The authors' side of MedAgentsBench for MedOmni's parity rules: the Hugging Face copy of their questions, their own
prompt and scoring code, every answer they published on the hard set, and the accuracies their notebook prints."""
import hashlib
import json
import subprocess
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules
from medomni.pipeline.evaluate.protocol.spec import Comparison, Result, RunFolder, write_lines

HERE = Path(__file__).resolve().parent
IMAGE = "python:3.11-slim-bookworm"


class MedAgentsBench(ParityRules):
    authors = "the authors' Hugging Face copy, prompt, scoring code and published answers"
    jobs = 4

    def __init__(self, *args):
        super().__init__(*args)
        source_of = json.loads((self.built.score / "sources.json").read_text())
        self.case = {t: json.loads((p / "tests/case.json").read_text()) for t, p in self.tasks.items()}
        self.name = {f"{source_of[t]}/{c['realidx']}": t for t, c in self.case.items()}
        self.rows, self.known = {}, {}
        for f in sorted((self.data / "medagentsbench-hf").glob("*.parquet")):
            self.rows[f.stem] = pq.read_table(f, columns=["realidx", "question", "options", "answer_idx"]).to_pylist()
            for q in self.rows[f.stem]:  # a parquet column is there for every question, so a missing option is null
                q["options"] = {k: v for k, v in q["options"].items() if v is not None}
        self.found = self.their_code()

    def their_code(self):
        """What the authors' code says, from a container with no network."""
        for folder in ("in", "authors"):
            (self.work / folder).mkdir()
        (self.work / "in/questions.json").write_text(json.dumps(self.rows))
        with tarfile.open(self.data / "medagentsbench-repository/repository.tar.gz") as tar:
            keep = ("/data/", "/output/run-", "/plots/", "/baselines/MedPrompt/")
            tar.extractall(self.work / "authors", [m for m in tar if any(k in m.name for k in keep)], filter="data")
        [repo] = (self.work / "authors").iterdir()
        mounts = {repo: "/authors", self.work / "in": "/in", HERE / "templates/zero-shot/tests": "/tests", HERE: "/adapter"}
        done = subprocess.run(["docker", "run", "--rm", "--network", "none", *(x for a, b in mounts.items() for x in ("-v", f"{a.resolve()}:{b}:ro")),
                               IMAGE, "python", "-B", "/adapter/parity_in_image.py"], check=True, stdout=subprocess.PIPE, text=True)
        return json.loads(done.stdout)

    def authors_questions(self):
        return {self.name[q]: text for q, text in self.found["prompts"].items() if q in self.name}

    def our_question(self, task):  # below it is where to write the answer, which the README lists as a difference
        with open(self.tasks[task] / "instruction.md", encoding="utf-8", newline="") as f:  # some questions hold \r\n
            return f.read().partition("\n\nWrite your reply to `/workspace/answer.txt`")[0]

    def authors_key(self):
        return {self.name[i]: q["answer_idx"] for s, rows in self.rows.items() for q in rows if (i := f"{s}/{q['realidx']}") in self.name}

    def our_key(self, task):
        return self.case[task]["answer_idx"]

    def authors_answers(self):
        for run, _, model, method, _, rows in self.found["files"]:
            for question, said, theirs in rows:
                if question not in self.name:
                    continue
                task = self.name[question]
                files = self.work / "answers" / task / hashlib.sha256(repr(said).encode()).hexdigest()[:16]
                if not files.is_dir():
                    (files / "workspace").mkdir(parents=True)
                    if isinstance(said, str):
                        (files / "workspace/answer.txt").write_text(said)
                yield Answer(task, files, float(theirs), f"{run}/{model}/{method}")

    def our_score(self, answer):
        """Many runs gave the same letter to the same question: the task's tests see it once."""
        if answer.files not in self.known:
            self.known[answer.files] = super().our_score(answer)
        return self.known[answer.files]

    def benchmark_score(self):
        """Every accuracy their notebook prints for the hard set, made again from our task scores by our score.py.

        Their runs leave out three questions whose text they corrected later, and some methods have no run on every source.
        So this compares what they printed, instead of whole runs of the set."""
        ours = {(a.run, a.task): got for a, got in self._scored()}
        case, runs = {c.task: c for c in self.cases}, defaultdict(dict)
        for run, source, model, method, whole, rows in self.found["files"]:
            if whole and source != "afrimedqa":
                if any(q not in self.name for q, _, _ in rows):
                    raise NotPossible("the authors publish accuracies for whole source datasets, and this set holds a part of each")
                runs[f"{run}/{model}/{method}"][source] = [self.name[q] for q, _, _ in rows]
        made = defaultdict(dict)
        for run, sources in runs.items():
            folder = RunFolder(Path(tempfile.mkdtemp(dir=self.work)))
            write_lines(folder.results, [Result(task=t, template=case[t].template, case=case[t].case, status="graded", rewards={"reward": ours[run, t]})
                                         for tasks in sources.values() for t in tasks])
            score = self._official(folder)
            made[run] = {**score.parts, **({} if score.value is None else {"average": score.value})}
        compared = same = 0
        for table, what, model, method, text in self.found["published"]:
            if text == "N/A":
                continue
            values = [made[r][what] for n in range(3 if table == "3 runs" else 1) if what in made.get(r := f"run-{n}/{model}/{method}", {})]
            spread = f" ± {np.std(values, ddof=1):.1f}" if len(values) > 1 else ""
            compared, same = compared + 1, same + (bool(values) and f"{np.mean(values):.1f}{spread}" == text)
        return Comparison(against="the accuracies printed in the authors' notebook, per source dataset and average", compared=compared, same=same)


if __name__ == "__main__":
    MedAgentsBench.main()
