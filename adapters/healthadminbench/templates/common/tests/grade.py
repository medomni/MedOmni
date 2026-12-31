"""The authors' scoring code, on the state their browser was left in. No reward means that our side failed."""
import json
import sys
from pathlib import Path

from loguru import logger

logger.remove()  # their log repeats the answer key
from harness.config import TaskV2
from harness.evaluation import evaluate_episode

out, record = Path("/logs/verifier"), Path("/record")
out.mkdir(parents=True, exist_ok=True)
state, steps = record / "final_state.json", record / "steps.jsonl"
if not state.is_file():
    sys.exit("the browser left no state: our failure, no reward")
steps = [json.loads(x) for x in steps.read_text().splitlines()] if steps.is_file() else []
if any("broken" in s for s in steps):
    sys.exit("the browser broke during the run: our failure, no reward")
result = evaluate_episode(TaskV2(**json.loads(Path("/tests/task.json").read_text())), json.loads(state.read_text()))
rows = result.eval_results
(out / "detail.json").write_text(json.dumps({"steps": len(steps), "evals": rows}))
if any(r["error_type"] == "infra_failure" for r in rows):
    sys.exit("the judge could not be reached: our failure, no reward")
(out / "reward.json").write_text(json.dumps({"reward": int(result.passed), "subtasks_passed": sum(r["success"] for r in rows), "subtasks": len(rows)}))
