"""The authors' score: the accuracy on each source dataset, then the plain average of nine. They leave AfriMedQA out of it."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

AVERAGED = ("medqa", "pubmedqa", "medmcqa", "medbullets", "mmlu", "mmlu-pro", "medexqa", "medxpertqa-r", "medxpertqa-u")

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
source_of = json.loads((Path(__file__).parent / "sources.json").read_text())
right = defaultdict(list)
for r in map(json.loads, (a.run / "results.jsonl").read_text().splitlines()):  # a question not answered in time is wrong
    right[source_of[r["task"]]].append(r["status"] == "graded" and r["rewards"]["reward"] == 1)
parts = {s: sum(x) / len(x) * 100 for s, x in right.items()}
missing = [s for s in AVERAGED if s not in parts]
a.out.write_text(json.dumps({"value": None if missing else sum(parts[s] for s in AVERAGED) / len(AVERAGED), "parts": parts,
                             "undefined": f"no average without {', '.join(missing)}" if missing else ""}))
