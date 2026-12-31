"""The authors' side of FHIR-AgentBench for MedOmni's parity rules: their questions, their answer key and their scoring script.

They publish no agent answers, and the judge is a model that this check never calls. So the scoring comparison gives made-up
answers to their script and to our tests, with the same fixed replies in the judge's place. It shows that we hand their
script the right things. It says nothing about how well the judge judges.
"""
import ast
import csv
import json
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

#: Stands in the judge's place inside a container with no network: fixed replies, no model.
FIXED_REPLIES = '''
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][0]["content"]
        given = asked.rsplit("- Model answer:", 1)[-1] if "### Final Input:" in asked else asked.split("\\nAnswer:\\n", 1)[1].split("\\n---", 1)[0]
        says = "01"["accept this" in given] if "### Final Input:" in asked else "no answer" if "nothing found" in given else "question answered"
        body = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "o4-mini", "choices": [{"index": 0, "finish_reason": "stop",
                           "message": {"role": "assistant", "content": says}}], "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
HTTPServer(("127.0.0.1", 9000), H).serve_forever()
'''
JUDGE = ["-e", "OPENAI_API_KEY=none", "-e", "OPENAI_BASE_URL=http://127.0.0.1:9000/v1", "-e", "JUDGE_MODEL=o4-mini"]
START = "python3 /standin/judge.py & for i in $(seq 50); do (echo > /dev/tcp/127.0.0.1/9000) 2>/dev/null && break; sleep 0.1; done; "
#: None is an agent that wrote nothing.
MADE_UP = {"accepted": "accept this", "refused": "refuse this", "nothing-found": "nothing found", "too-long": "Input tokens exceeded: accept this", "none": None}


class FhirAgentBench(ParityRules):
    authors = "the authors' final dataset"
    jobs = 4
    #: How many questions the scoring comparison takes, spread evenly over the set.
    sample = 30

    def __init__(self, *args):
        super().__init__(*args)
        self.repo = self.data / "fhir-agentbench"
        with open(self.repo / "final_dataset/questions_answers_sql_fhir.csv", newline="", encoding="utf-8") as f:
            self.theirs = {f"question-{r['question_id']}": r for r in csv.DictReader(f)}

    def authors_questions(self):  # as their curate_input_dataset writes it
        return {t: f"Question: {r['question']}\nContext:\nPatient FHIR ID is {r['patient_fhir_id']}." + (f"\n{r['assumption']}" if r["assumption"] else "")
                for t, r in self.theirs.items()}

    def our_question(self, task):  # above it is how to reach the record server, which the README lists as a difference
        text = super().our_question(task)
        return text[text.index("Question: "):]

    def authors_key(self):
        """The right answer, and the records it rests on."""
        return {t: (r["true_answer"], {k: sorted(v) for k, v in ast.literal_eval(r["true_fhir_ids"]).items()}) for t, r in self.theirs.items()}

    def our_key(self, task):
        """The key in the task's tests, with only the records that our shared store really holds."""
        with open(self.tasks[task] / "tests/authors/final_dataset/questions_answers_sql_fhir.csv", newline="", encoding="utf-8") as f:
            row, = csv.DictReader(f)
        db = sqlite3.connect(f"file:{self.built.shared / 'records/records.sqlite'}?mode=ro&immutable=1", uri=True)
        try:
            return row["true_answer"], {k: sorted(i for i in ids if db.execute("SELECT 1 FROM records WHERE type = ? AND id = ?", (k, i)).fetchone())
                                        for k, ids in ast.literal_eval(row["true_fhir_ids"]).items()}
        finally:
            db.close()

    def authors_answers(self):
        """Made-up answers, scored all at once by the authors' own script against their whole dataset."""
        tasks = list(self.tasks)[::max(1, len(self.tasks) // self.sample)][:self.sample]
        rows, answers = [], []
        for name, text in MADE_UP.items():
            for t in tasks:
                r = self.theirs[t]
                rows.append({"question_id": f"{r['question_id']}", "question": r["question"], "true_answer": r["true_answer"], "assumption": r["assumption"] or None,
                             "question_with_context": "", "patient_fhir_id": r["patient_fhir_id"], "agent_answer": text, "agent_fhir_resources": None if text is None else {},
                             "trace": [], "error": "the agent wrote no answer" if text is None else None, "usage": None})
                answers.append((name, t, text))
        (self.work / "standin").mkdir()
        (self.work / "standin/judge.py").write_text(FIXED_REPLIES)
        given = self.work / "given"
        shutil.copytree(self.repo, given / "repo")
        (given / "answers.json").write_text(json.dumps(rows))
        image, = self.images(tasks[:1]).values()
        done = subprocess.run(["docker", "run", "--rm", "--network", "none", *JUDGE, "-v", f"{self.work / 'standin'}:/standin:ro", "-v", f"{given}:/given", "-w", "/given/repo", image,
                               "bash", "-c", START + "python3 evaluation_metrics.py --input /given/answers.json --output_dir /given/out --model o4-mini --num_processes 1"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if done.returncode or "Error processing during" in done.stdout:
            raise SystemExit("the authors' script failed:\n" + done.stdout[-2000:])
        for (name, t, text), scored in zip(answers, json.loads((given / "out/answers_eval.json").read_text()), strict=True):
            if f"question-{scored['question_id']}" != t:
                raise SystemExit("the authors' script changed the order of the answers")
            files = self.work / "answers" / name / t
            (files / "record").mkdir(parents=True)
            (files / "record/calls.jsonl").touch()
            (files / "workspace").mkdir()
            if text is not None:
                (files / "workspace/answer.txt").write_text(text)
            yield Answer(t, files, float(scored["answer_correctness"]), name)

    def our_score(self, answer):
        """As the common rule, with the fixed replies beside the tests in the same container."""
        tests, logs = self.tasks[answer.task] / "tests", Path(tempfile.mkdtemp(dir=self.work))
        mounts = [x for p in sorted(answer.files.iterdir()) for x in ("-v", f"{p.resolve()}:/{p.name}")]
        subprocess.run(["docker", "run", "--rm", "--network", "none", *JUDGE, "-v", f"{self.work / 'standin'}:/standin:ro", "-v", f"{tests.resolve()}:/tests:ro",
                        "-v", f"{logs}:/logs/verifier", *mounts, self._images[(tests / "Dockerfile").read_text()], "bash", "-c", START + "bash /tests/test.sh"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return float(json.loads((logs / "reward.json").read_text())["reward"]) if (logs / "reward.json").is_file() else None

    def task_scores(self):
        found = super().task_scores()
        return found.model_copy(update={"against": "the authors' scoring script, on made-up answers, with the same fixed replies in place of the judge"})

    def authors_benchmark_scores(self):
        raise NotPossible("the authors publish their mean scores, but not the answers behind them")


if __name__ == "__main__":
    FhirAgentBench.main()
