"""The authors' verdict score: accuracy over the set, with macro-F1 over the four classes beside it.

The verdict is the only part of their score that needs no model. They also report process and policy scores, judged
by a model after the run; those are not computed here, and the README says so.

Each task's verdict arrives as a number, because a reward is a number. The expected verdict comes from `truth.json`,
written by `cases.py` into the set's `score/` folder, which sits beside this file and which no task mounts.
"""
import argparse
import json
from pathlib import Path

LABELS = ["YES", "NO", "INDETERMINATE_LACK_OF_DATA", "INDETERMINATE_MEDICAL_AMBIGUITY"]

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
truth = json.loads((Path(__file__).parent / "truth.json").read_text())

# A task with no rewards never reached the authors' grader. It has no verdict, which is a wrong answer and not a
# missing one: their own runs count a missing report as wrong.
got = [(truth[r["case"]]["label"], int(r["rewards"]["verdict"]) if r["rewards"] else -1,
        r["rewards"] or {}) for r in rows]


def f1(label):
    i = LABELS.index(label)
    tp = sum(want == label and is_ == i for want, is_, _ in got)
    said = sum(is_ == i for _, is_, _ in got)
    due = sum(want == label for want, _, _ in got)
    if not due:
        return None
    p = tp / said if said else 0.0
    r = tp / due
    return 2 * p * r / (p + r) if p + r else 0.0


here = [x for x in (f1(c) for c in LABELS) if x is not None]
right = sum(want == (LABELS[is_] if 0 <= is_ < len(LABELS) else None) for want, is_, _ in got)
parts = {"questions": len(got), "scenarios": len({truth[r["case"]]["scenario"] for r in rows}),
         "classes_asked_for": len(here),
         "no_verdict": sum(is_ < 0 for _, is_, _ in got),
         "no_report": sum(not w.get("report_present", 0) for _, _, w in got)}
if here:
    parts["macro_f1"] = round(sum(here) / len(here), 4)
for k in ("grounding_id_precision", "policy_f1"):
    these = [w[k] for _, _, w in got if k in w]
    if these:
        parts[k] = round(sum(these) / len(these), 4)
for c in LABELS:
    x = f1(c)
    if x is not None:
        parts[f"f1_{c.lower()}"] = round(x, 4)

if not got:
    a.out.write_text(json.dumps({"value": None, "parts": parts, "undefined": "the run has no task"}))
else:
    a.out.write_text(json.dumps({"value": round(100 * right / len(got), 2), "parts": parts}))
