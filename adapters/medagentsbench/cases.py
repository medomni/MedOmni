"""The authors' hard questions as cases. Every question is asked in one way: the authors' zero-shot prompt."""
import argparse
import json
import re
from pathlib import Path

SOURCES = ("medqa", "pubmedqa", "medmcqa", "medbullets", "mmlu", "mmlu-pro", "medexqa", "medxpertqa-r", "medxpertqa-u", "afrimedqa")


def two_of(rows):
    """The first question, and the next one with another number of options if there is one."""
    return [rows[0], next((r for r in rows[1:] if len(r["options"]) != len(rows[0]["options"])), rows[1])]


def script(answer):
    return f"#!/bin/bash\nprintf '{answer}' > /workspace/answer.txt\n"


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
source_of = {}
with open(a.out / "cases.jsonl", "w") as cases:
    for source in SOURCES:
        rows = [json.loads(x) for x in open(a.data / f"medagentsbench/{source}.jsonl", encoding="utf-8")]
        for q in two_of(rows) if a.set == "small" else rows:
            case = f"{source}-{re.sub('[^a-z0-9]+', '-', str(q['realidx']).lower())}"
            options = " ".join(f"({k}) {v}" for k, v in q["options"].items())
            cases.write(json.dumps({"template": "zero-shot", "case": case, "values": {"question": q["question"], "options": options}}) + "\n")
            source_of[f"zero-shot-{case}"] = source
            files, key = a.out / "files" / f"zero-shot-{case}", q["answer_idx"]
            (files / "tests").mkdir(parents=True)
            (files / "solution").mkdir()
            (files / "tests/case.json").write_text(json.dumps({"realidx": q["realidx"], "answer_idx": key}))
            (files / "solution/solve.sh").write_text(script(key))
            (files / "solution/wrong.sh").write_text(script(next(k for k in q["options"] if k != key)))
            (files / "solution/broken.sh").write_text(script("\\000\\377not a letter"))
(a.out / "score/sources.json").write_text(json.dumps(source_of, indent=1))
