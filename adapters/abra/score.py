"""The authors' overall score, the mean of every task's own score, and the parts of their Table 4: each tier's planning, execution and outcome."""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
tiers = json.loads((Path(__file__).parent / "tiers.json").read_text())


def mean(name, some):
    return round(sum((r["rewards"] or {}).get(name, 0) for r in some) / len(some), 4)


parts = {}
for tier in ("easy", "medium", "hard"):
    if some := [r for r in rows if tiers[r["task"]] == tier]:
        parts |= {f"{tier} {name}": mean(name, some) for name in ("planning", "execution", "outcome")} | {f"{tier} average": mean("reward", some)}
a.out.write_text(json.dumps({"value": mean("reward", rows), "parts": parts}))
