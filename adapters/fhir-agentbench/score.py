"""The authors' three means: answer correctness, and the precision and recall of the records the agent got."""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
no_evidence = set(json.loads((Path(__file__).parent / "no_evidence.json").read_text()))


def rewards(r):
    """The authors score an agent that gave nothing as wrong, with recall 0, or as right, with 1 and 1, if there was nothing to find."""
    if r["rewards"] is None:
        return {"reward": 1, "precision": 1, "recall": 1} if r["task"] in no_evidence else {"reward": 0, "recall": 0}
    return r["rewards"]


def mean(values):
    return round(sum(values) / len(values), 4)


parts = {p: [rewards(r)[p] for r in rows if p in rewards(r)] for p in ("precision", "recall")}
a.out.write_text(json.dumps({"value": mean([rewards(r)["reward"] for r in rows]),
                             "parts": {p: mean(v) for p, v in parts.items() if v}}))
