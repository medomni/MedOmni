"""The authors' score: the mean reward over tasks. A task the agent did not finish in time counts 0, as in their run.py."""
import argparse
import json
from pathlib import Path
from statistics import mean

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
a.out.write_text(json.dumps({"value": round(mean(r["rewards"]["reward"] if r["status"] == "graded" else 0.0 for r in rows), 6)}))
