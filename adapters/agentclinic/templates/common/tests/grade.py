"""Hand the doctor's diagnosis to the authors' own compare_results, which asks the judge."""
import json
import pathlib
import sys

import authors
from authors import agentclinic

out = pathlib.Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
record = pathlib.Path("/record/encounter.jsonl")
if not record.is_file():
    sys.exit("the clinic left no record: our failure, no reward")
rows = [json.loads(x) for x in record.read_text().splitlines()]
said = next((r["diagnosis"] for r in rows if "diagnosis" in r), None)
calls = [r for r in rows if "model" in r or "model_error" in r]
if calls and "model_error" in calls[-1]:
    sys.exit("the clinic's model was not answering when the encounter ended: our failure, no reward")
judges = []
authors.note = lambda **row: judges.append(row.get("model"))
right = said is not None and agentclinic.compare_results(said, json.loads(pathlib.Path("case.json").read_text())["diagnosis"], "gpt4", None) == "yes"
(out / "detail.json").write_text(json.dumps({
    "status": "no_diagnosis" if said is None else "graded", "turns": sum(bool({"patient", "measurement", "diagnosis"} & set(r)) for r in rows),
    "simulator_models": sorted({r["model"] for r in rows if "model" in r}), "judge_model": judges[-1] if judges else None}))
(out / "reward.txt").write_text(str(int(right)))
