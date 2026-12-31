"""The authors' side of MedAgentBench for MedOmni's parity rules: their questions, and 900 published answers."""
import json
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules


def record(history):
    """A published conversation as our record server would have noted it, read as the authors' runner reads it."""
    for said, reply in zip(history[1::2], history[2::2]):
        text = said["content"].strip().replace("```tool_code", "").replace("```", "").strip()
        if text.startswith("GET"):
            yield {"method": "GET", "url": "/fhir/" + text[3:].strip().split("/fhir/", 1)[-1], "status": 200}
        elif text.startswith("POST"):
            url, _, body = text.partition("\n")
            row = {"method": "POST", "url": "/fhir/" + url[4:].strip().split("/fhir/", 1)[-1]}
            ok = reply["content"].startswith("POST request accepted")
            yield {**row, "status": "accepted", "payload": json.loads(body)} if ok else {**row, "status": "invalid", "raw": body}


class MedAgentBench(ParityRules):
    authors = "the authors' questions, and their runner with gpt-4o-mini as Harbor published it"

    def __init__(self, *args):
        super().__init__(*args)
        self.theirs = json.loads((self.data / "medagentbench/test_data_v2.json").read_text())
        self.name = [q["id"].replace("_", "-") for q in self.theirs]

    def authors_questions(self):
        return {t: f"Context: {q['context']}\n\nQuestion: {q['instruction']}" for t, q in zip(self.name, self.theirs)}

    def our_question(self, task):  # above it is how to call our record server, which the README lists as a difference
        text = super().our_question(task)
        return text[text.index("Context: "):]

    def explain(self, task, ours, theirs):
        if ours.replace("’", "'").strip() == theirs.replace("’", "'").strip():
            return "a straight apostrophe is now a curly one, like the others of its kind"
        return ""

    def authors_key(self):
        raise NotPossible("the authors publish no key; their scoring code works it out, and `bench check` shows that it accepts our right answers")

    def published(self):
        """(run, task, conversation, answer, whether the authors' side accepted it)"""
        for run in sorted((self.data / "medagentbench-runs").glob("run*.json")):
            for x in json.loads(run.read_text())["custom"]["raw_results"]:
                if not x["history"][0]["content"].rstrip().endswith(self.theirs[x["index"]]["instruction"].strip()):
                    raise SystemExit(f"{run.name}: answer {x['index']} is to another question")
                if self.name[x["index"]] in self.tasks:
                    yield run.stem, self.name[x["index"]], x["history"], x["result"], x["status"] == "completedCorrect"

    def authors_answers(self):
        for run, task, history, result, right in self.published():
            files = self.work / run / task
            for folder in ("record", "workspace"):
                (files / folder).mkdir(parents=True)
            (files / "record/calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in record(history)))
            if result is not None:
                (files / "workspace/answer.json").write_text(result)
            yield Answer(task, files, float(right), run)

    def authors_benchmark_scores(self):
        right = {}
        for run, _, _, _, ok in self.published():
            right.setdefault(run, []).append(ok)
        return {run: round(100 * sum(v) / len(v), 2) for run, v in right.items()}


if __name__ == "__main__":
    MedAgentBench.main()
