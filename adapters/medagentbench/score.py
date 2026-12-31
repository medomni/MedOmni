"""The authors' score: the share of tasks done right, in all, for looking up (query) and for acting (action)."""
import argparse
import json
from pathlib import Path

ACTION = {"task3", "task5", "task8", "task9", "task10"}

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]


def rate(rows):  # an agent that runs out of time has not done the task
    return round(100 * sum(r["status"] == "graded" and r["rewards"]["reward"] for r in rows) / len(rows), 2)


a.out.write_text(json.dumps({"value": rate(rows), "parts": {
    "query": rate([r for r in rows if r["template"] not in ACTION]),
    "action": rate([r for r in rows if r["template"] in ACTION])}}))
