"""The authors' score: the share of right answers in each concept, averaged over the concepts; and the same for each level."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
levels = json.loads((Path(__file__).parent / "levels.json").read_text())
right = defaultdict(list)
for r in map(json.loads, (a.run / "results.jsonl").read_text().splitlines()):  # out of time: not done
    right[r["template"]].append(r["rewards"]["reward"] if r["status"] == "graded" else 0.0)
rate = {t: 100 * mean(x) for t, x in right.items()}
parts = {f"level {n}" + ("+" if n == 3 else ""): [v for t, v in rate.items() if levels[t] == n] for n in (1, 2, 3)}
a.out.write_text(json.dumps({"value": round(mean(rate.values()), 2), "parts": {k: round(mean(v), 2) for k, v in parts.items() if v}}))
