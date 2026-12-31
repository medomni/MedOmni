"""The authors' headline: the share of tasks passed. Their grader gives each task 1.0 or 0.0."""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
passed = [r for r in rows if r["status"] == "graded" and (r["rewards"] or {}).get("reward", 0) >= 1.0]
hard = [r for r in rows if r["template"] == "hard"]
plain = [r for r in rows if r["template"] == "plain"]


def rate(part):
    return round(100 * sum(r in passed for r in part) / len(part), 2) if part else 0.0


a.out.write_text(json.dumps({"value": rate(rows), "parts": {"plain": rate(plain), "hard": rate(hard), "tasks": len(rows)}}))
