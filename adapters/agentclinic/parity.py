"""The authors' side of AgentClinic for MedOmni's parity rules: their whole program, run with fixed replies in place of
every LLM, and 66 published conversations."""
import json
import re
import subprocess
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

HERE = Path(__file__).parent
IMAGE = "python:3.12-slim-bookworm"


def said(log):
    """The published logs as (the doctor's lines, the replies), one for each case in order."""
    for block in re.split(r"^(?=Doctor \[5%\]: )", log, flags=re.M)[1:]:
        rows = re.findall(r"^(Doctor|Patient|Measurement) \[\d+%\]: (.*)$", block, re.M)
        yield [t for who, t in rows if who == "Doctor"], [t for who, t in rows if who != "Doctor"]


class AgentClinic(ParityRules):
    authors = "the authors' own program, run with fixed replies in place of every LLM"
    jobs = 4

    def __init__(self, *args):
        super().__init__(*args)
        if (self.data / "agentclinic-runs").is_dir():
            self.authors += ", and 66 published conversations with gpt-4o-mini"
        code, out = self.work / "code", self.work / "authors"
        code.mkdir()
        out.mkdir()
        (code / "agentclinic.py").write_bytes((self.data / "agentclinic/agentclinic.py").read_bytes())
        (code / "authors.py").write_bytes((HERE / "authors.py").read_bytes())
        data = (self.data / "agentclinic").resolve()
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{code}:/code:ro", "-v", f"{data}:/data:ro", "-v", f"{out}:/out", "-w", "/data",
                        "-v", f"{HERE / 'parity_in_image.py'}:/parity.py:ro", "-e", "PYTHONPATH=/code", "-e", "PYTHONDONTWRITEBYTECODE=1", IMAGE, "python3", "/parity.py", "authors"], check=True)
        self.theirs = json.loads((out / "authors.json").read_text())

    def authors_questions(self):
        return {t: x["question"] for t, x in self.theirs.items()}

    def our_question(self, task):  # below it is how to reach the clinic, which the README lists as a difference
        return super().our_question(task).split("\n## How to talk")[0]

    def authors_key(self):
        return {t: x["diagnosis"] for t, x in self.theirs.items()}

    def our_key(self, task):
        return json.loads((self.tasks[task] / "tests/case.json").read_text())["diagnosis"]

    def answer(self, task, run, lines, calls, score):
        files = self.work / "answers" / run / task / "replay"
        files.mkdir(parents=True)
        (files / "encounter.json").write_text(json.dumps({"lines": lines, "calls": calls}))
        return Answer(task, files.parent, score, run)

    def authors_answers(self):
        for task, x in self.theirs.items():
            if task in self.tasks:
                yield self.answer(task, "scripted", x["lines"], x["calls"], x["score"])
        runs = self.data / "agentclinic-runs"
        for log in sorted(runs.glob("*.log")) if runs.is_dir() else ():
            results = [json.loads(x) for x in log.with_suffix(".jsonl").read_text().splitlines()]
            for r, (lines, replies) in zip(results, said(log.read_text()), strict=True):
                if len(lines) != r["turns"] or r["diagnosis"] not in (None, lines[-1]):
                    raise SystemExit(f"{log.name}: case {r['scenario_id']} is read wrongly")
                task, calls = f"medqa-{r['scenario_id']:03}", [{"reply": t} for t in replies]
                if task in self.tasks:
                    yield self.answer(task, log.stem, lines, calls + [{"reply": r["moderator_reply"]}] * (r["diagnosis"] is not None), float(r["correct"]))

    def our_score(self, answer):
        """The whole encounter again in our clinic, then the task's own tests."""
        task, logs = self.tasks[answer.task], answer.files / "logs"
        logs.mkdir()
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{task / 'environment/clinic'}:/app:ro", "-v", f"{task / 'tests'}:/tests:ro",
                        "-v", f"{answer.files / 'replay'}:/replay:ro", "-v", f"{logs}:/logs/verifier", "-v", f"{HERE / 'parity_in_image.py'}:/parity.py:ro",
                        "-e", "PYTHONDONTWRITEBYTECODE=1", self._images[(task / "tests/Dockerfile").read_text()], "python3", "/parity.py", "ours"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return float((logs / "reward.txt").read_text()) if (logs / "reward.txt").is_file() else None

    def authors_benchmark_scores(self):
        raise NotPossible("no published run answers every case: three runs have 22 MedQA cases each, and the paper gives only percentages")


if __name__ == "__main__":
    AgentClinic.main()
