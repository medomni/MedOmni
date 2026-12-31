"""MedAgentsBench's cases: the authors' hard questions, asked with their zero-shot prompt. It comes from a list of questions."""
import json
import re

from medomni.pipeline.construct.templates import Case, TemplateBuilder

SOURCES = ("medqa", "pubmedqa", "medmcqa", "medbullets", "mmlu", "mmlu-pro", "medexqa", "medxpertqa-r", "medxpertqa-u", "afrimedqa")


class Questions(TemplateBuilder):
    name, version = "medagentsbench", "1"

    def cases(self):
        for source in SOURCES:
            rows = [json.loads(x) for x in open(self.data / f"medagentsbench/{source}.jsonl", encoding="utf-8")]
            for q in two_of(rows) if self.set == "small" else rows:
                right = q["answer_idx"]
                yield Case(
                    "zero-shot", f"{source}-{re.sub('[^a-z0-9]+', '-', str(q['realidx']).lower())}",
                    {"question": q["question"], "options": " ".join(f"({k}) {v}" for k, v in q["options"].items())},
                    hidden={"tests/case.json": json.dumps({"realidx": q["realidx"], "answer_idx": right}),
                            "solution/solve.sh": write(right),
                            "solution/wrong.sh": write(next(k for k in q["options"] if k != right)),
                            "solution/broken.sh": write("\\000\\377not a letter")},
                    about={"source": source})


def two_of(rows):
    """The first question, and the next one with another number of options if there is one."""
    return [rows[0], next((r for r in rows[1:] if len(r["options"]) != len(rows[0]["options"])), rows[1])]


def write(answer):
    return f"#!/bin/bash\nprintf '{answer}' > /workspace/answer.txt\n"
