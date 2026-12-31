"""Wraps the authors' evaluate(). It returns 0 for any error, its own too, so we first prove that the grader works."""
import json, sys
from pathlib import Path

sys.path.insert(0, "/tests/benchmark")
from evaluate import evaluate, resolve_ground_truth
from lib.compare import read_benchmark_csv
from lib.db import load_task_config, resolve_task_dir

task, answer = sys.argv[1], Path(sys.argv[2])
logs = Path("/logs/verifier")


def write(status, score, **more):
    (logs / "detail.json").write_text(json.dumps({"status": status, **more}))
    (logs / "reward.txt").write_text(str(score))
    sys.exit(0)


keys = load_task_config(resolve_task_dir(task))["evaluation"]["key_columns"]
own = evaluate(task, str(resolve_ground_truth(task)))
assert own["reward"] == 1.0, "the reference answer does not score 1.0 against itself"
if not answer.is_file() or answer.stat().st_size == 0:
    write("no_answer", 0)
try:
    missing = [k for k in keys if k not in read_benchmark_csv(str(answer)).columns]
except Exception as e:
    write("bad_format", 0, why=type(e).__name__)
if missing:
    write("bad_format", 0, why="missing key columns", missing=missing)
r = evaluate(task, str(answer))
if r["errors"]:
    write("bad_format", 0, why="the comparison failed")
# pytest_output is left out on purpose: the authors print up to five mismatching rows per column in it.
keep = ("reward", "match_rates", "key_precision", "extra_keys", "agent_unique_keys", "passed", "failed", "total")
write("graded", r["reward"], **{k: r[k] for k in keep})
