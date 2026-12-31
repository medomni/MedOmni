"""Turn the monitor's record into the authors' prediction file, and score it with the authors' evaluator."""
import json, sys, time
from pathlib import Path

sys.path.insert(0, "/tests/upstream")
from config.config import Config
from evaluation.evaluate import run
from evaluation.predictions import validate_prediction
from utils.json_parse import parse_json_dict_or_raise

TESTS, LOGS, WORK = Path("/tests"), Path("/logs/verifier"), Path("/tmp/grade")
started = time.time()
spec = json.loads((TESTS / "asked.json").read_text())
calls = [json.loads(x) for x in Path("/record/calls.jsonl").read_text().splitlines()]
answers = {c["window"]: c["text"] for c in calls if c["kind"] == "answer"}


def record(number, sample_id):
    """As the authors' runner does it: a missing or unreadable answer is a failed prediction, never left out."""
    out = {"sample_id": sample_id, "task": spec["task"], "prediction": None, "error": None}
    try:
        if number not in answers:
            raise ValueError("no answer")
        p = parse_json_dict_or_raise(answers[number])
        if spec["task"] == "recommendation":
            p["recommended_actions"] = p["recommended_actions"][:spec["top_k"]]
        validate_prediction(spec["task"], p)
        out["prediction"] = p
    except Exception as e:
        out["error"] = {"type": type(e).__name__, "message": str(e) or "unreadable"}
    return out


records = [record(n, s) for n, s in enumerate(spec["asked"], 1)]
WORK.mkdir(parents=True)
(WORK / "predictions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))

import pandas as pd
summary, rows = {}, {}
for name in spec["scorers"]:
    (WORK / f"{name}.json").write_text(json.dumps({
        "protocol": "realicu-v1", "task": name, "labels_dir": "/tests/labels", "execution": {"num_workers": 1},
        "evaluation": {"top_k_actions": 5},
        "matcher": {"backend": "pubmedbert", "similarity_threshold": 0.5, "encoder": {
            "model_name": "/opt/pubmedbert", "device": "cpu", "batch_size": 64, "local_files_only": True}}}))
    m = run(Config(WORK / f"{name}.json"), WORK / "predictions.jsonl", WORK / name)
    summary[name] = m["summary"]
    rows[name] = json.loads(pd.read_csv(WORK / name / "details.csv", dtype={"stay_id": str}).to_json(orient="records"))

parts = [min(1.0, summary[n]["acc" if n == "patient_status" else "recall"]) for n in spec["scorers"]]
read = [r for r in records if r["error"] is None]
status = "graded" if read else "bad_format" if answers else "no_answer"
LOGS.mkdir(parents=True, exist_ok=True)
(LOGS / "detail.json").write_text(json.dumps({
    "status": status, "asked": len(records), "answered": len(answers), "readable": len(read),
    "refused_calls": sum(c["kind"] == "refused" for c in calls), "summary": summary, "rows": rows,
    "grader_seconds": round(time.time() - started, 1)}))
(LOGS / "reward.txt").write_text(str(sum(parts) / len(parts)))
