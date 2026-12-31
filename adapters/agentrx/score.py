"""AUROC over the whole set, as the authors' evaluation.py computes it, with their other measures as parts.

There is no score for one patient. A task that failed the form check has no probability, and the authors' pipeline
would not have a row for it either, so it is left out of the curve and counted in `answered`.

Each answer is read from the trial's own artifacts, where Harbor keeps the file `task.toml` names, and the true
labels from `labels.json`, which `cases.py` writes into the set's `score/` folder beside this file. Neither passes
through `results.jsonl`. An AUROC needs a patient who died and one who did not among the answers; with one
missing there is no number, and the score says why instead of reporting 0.
"""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
labels = json.loads((Path(__file__).parent / "labels.json").read_text())


def said(r):
    """The probability the agent wrote, from the answer file Harbor kept for this trial."""
    if r["status"] != "graded" or not (r["rewards"] or {}).get("reward") or not r.get("trial"):
        return None
    f = a.run / r["trial"] / "artifacts/workspace/answer.json"
    if not f.is_file():
        return None
    try:
        p = float(json.loads(f.read_text())["probability"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
    return p if 0.0 <= p <= 1.0 else None


pairs = [(p, labels[r["case"]]) for r in rows if (p := said(r)) is not None]


def auroc(pairs):
    """Rank-based, ties shared: the value roc_auc_score gives."""
    ones = sum(y for _, y in pairs)
    zeros = len(pairs) - ones
    if not ones or not zeros:
        return None
    order = sorted(range(len(pairs)), key=lambda i: pairs[i][0])
    ranks, i = [0.0] * len(pairs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and pairs[order[j + 1]][0] == pairs[order[i]][0]:
            j += 1
        shared = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = shared
        i = j + 1
    return (sum(r for r, (_, y) in zip(ranks, pairs) if y) - ones * (ones + 1) / 2) / (ones * zeros)


def auprc(pairs):
    ones = sum(y for _, y in pairs)
    if not ones:
        return None
    seen = hit = 0
    total = 0.0
    for _, y in sorted(pairs, key=lambda p: -p[0]):
        seen += 1
        if y:
            hit += 1
            total += hit / seen
    return total / ones


said = [(p, y) for p, y in pairs]
guess = [(int(p > 0.5), y) for p, y in said]
right = sum(g == y for g, y in guess)
tp = sum(g and y for g, y in guess)
value = auroc(said)
parts = {"answered": len(said), "tasks": len(rows), "positives": sum(y for _, y in said)}
if auprc(said) is not None:
    parts["auprc"] = round(auprc(said), 4)
if guess:
    parts["accuracy"] = round(right / len(guess), 4)
if sum(g for g, _ in guess):
    parts["precision"] = round(tp / sum(g for g, _ in guess), 4)
if sum(y for _, y in guess):
    parts["recall"] = round(tp / sum(y for _, y in guess), 4)

if value is not None:
    a.out.write_text(json.dumps({"value": round(value, 4), "parts": parts}))
else:
    why = ("no answer had the shape the authors' pipeline needs" if not said else
           "every patient among the answers has the same outcome, so the answers cannot be ranked")
    a.out.write_text(json.dumps({"value": None, "parts": parts, "undefined": why}))
