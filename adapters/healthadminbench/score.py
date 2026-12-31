"""The authors' two scores: the share of tasks with every check passed, and the share of all checks passed (subtask success)."""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
checks = json.loads((Path(__file__).parent / "subtasks.json").read_text())


def rate(part, whole):
    return round(100 * part / whole, 2)


# like the authors, score the state an agent was in when its time ran out
got = [r["rewards"] or {"reward": 0, "subtasks_passed": 0} for r in rows]
a.out.write_text(json.dumps({"value": rate(sum(g["reward"] for g in got), len(rows)), "parts": {
    "subtask success": rate(sum(g["subtasks_passed"] for g in got), sum(checks[r["task"]] for r in rows))}}))
