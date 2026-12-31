"""The authors' numbers: each question is scored over the windows of a stay, and the stays are then averaged.

A task is one stay asked one question, so its own score already covers that stay's windows. This file averages those,
and pools every window to get the authors' own summary over the whole set, using their `evaluation` package, which
`cases.py` puts beside this file.

The per-window rows come from each trial's `verifier/detail.json` in the run folder, which is where the grader wrote
them. Nothing about a patient passes through `results.jsonl`.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]


def detail(r):
    """What the grader wrote into /logs/verifier, kept by Harbor in the run folder."""
    if not r.get("trial"):
        return None
    p = a.run / r["trial"] / "verifier" / "detail.json"
    return json.loads(p.read_text()) if p.is_file() else None


got = [(r, detail(r)) for r in rows]
graded = [(r, d) for r, d in got if d and d.get("rows")]
parts = {"tasks": len(rows), "stays": len({r["case"] for r in rows}),
         "without_a_grade": sum(d is None or not d.get("rows") for _, d in got),
         "windows_asked": sum(d["asked"] for _, d in graded),
         "windows_readable": sum(d["readable"] for _, d in graded)}

# Each question's own mean over the stays that were asked it.
per_question = defaultdict(list)
for r, d in graded:
    if (r["rewards"] or {}).get("reward") is not None:
        per_question[r["template"]].append(r["rewards"]["reward"])
for q, these in sorted(per_question.items()):
    parts[f"{q}_mean"] = round(sum(these) / len(these), 4)
    parts[f"{q}_stays"] = len(these)

# The authors' own summary over every window of the set, if their package came with this file.
pooled = defaultdict(list)
for _, d in graded:
    for name, these in d["rows"].items():
        pooled[name] += these
if pooled and (HERE / "upstream").is_dir():
    sys.path.insert(0, str(HERE / "upstream"))
    try:
        import pandas as pd
        from evaluation import active_risks, patient_status, recommendation
        for name, mod in (("patient_status", patient_status), ("active_risks", active_risks),
                          ("recommendation", recommendation)):
            if pooled.get(name):
                # Their summary is a mapping of names to numbers; a part is one number, so it is flattened.
                for k, v in mod.summarize(pd.DataFrame(pooled[name])).items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        parts[f"{name}_{k}"] = round(float(v), 4)
    except Exception as e:  # their package needs more than this machine has: say so rather than invent a number
        parts["authors_summary_failed"] = 1
        print(f"the authors' summary was not computed: {type(e).__name__}: {e}", file=sys.stderr)

means = [sum(v) / len(v) for v in per_question.values()]
if not means:
    a.out.write_text(json.dumps({"value": None, "parts": parts,
                                 "undefined": "no stay was graded, so there is nothing to average"}))
else:
    a.out.write_text(json.dumps({"value": round(100 * sum(means) / len(means), 2), "parts": parts}))
