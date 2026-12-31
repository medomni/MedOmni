"""The authors' score. Their code scores all cases of a task together, the mean over the tasks of a category is the
category's score, and the mean of the four categories is the overall score.

It starts itself again in the tests' image, since the authors' code needs packages this machine may not have.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATEGORIES = ("perception", "inference", "generation", "deduction")


def mean(values):
    return sum(values) / len(values)


def official(run, out):
    sys.path.insert(0, str(HERE))
    import replay

    keys, entries = json.loads((HERE / "keys.json").read_text()), defaultdict(list)
    for row in map(json.loads, (run / "results.jsonl").read_text().splitlines()):
        key = keys[row["task"]]
        exp = replay.experiment(key["dataset"], key["task"])
        answer = run / row["trial"] / "artifacts/workspace" if row["trial"] and row["status"] == "graded" else Path("/nothing")  # out of time is no answer
        entries[key["dataset"], key["task"], key["category"], key["kind"]].append(replay.read(exp, key["GT"], answer))
    categories, kinds, failures = defaultdict(list), defaultdict(list), 0
    for (dataset, task, category, kind), found in entries.items():
        measures = replay.measures(replay.experiment(dataset, task), found)
        failures += measures.get("Failures", len(found))
        value = replay.headline(measures)[1]
        if value is not None:  # the authors leave a task without a value out of the mean
            categories[category].append(value)
            kinds[kind].append(value)
    parts = {name: round(mean(v), 6) for name, v in [*categories.items(), *kinds.items()]}
    value = sum(mean(categories[c]) / len(CATEGORIES) for c in CATEGORIES if categories[c])
    out.write_text(json.dumps({"value": round(value, 6), "parts": {**parts, "unread answers": failures}}))


ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
ap.add_argument("--inside", action="store_true")
a = ap.parse_args()
if a.inside:
    official(a.run, a.out)
else:
    with tempfile.TemporaryDirectory() as tmp:
        lines = [x for x in (HERE / "Dockerfile").read_text().splitlines() if not x.startswith("COPY")]
        (Path(tmp) / "Dockerfile").write_text("\n".join(lines) + "\n")
        image = subprocess.run(["docker", "build", "-q", tmp], check=True, capture_output=True, text=True).stdout.strip()
        (Path(tmp) / "out").mkdir()
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{HERE}:/score:ro", "-v", f"{a.run.resolve()}:/run-folder:ro", "-v", f"{tmp}/out:/out", "-w", "/tmp",
                        image, "python", "-B", "-W", "ignore", "/score/score.py", "--inside", "--run", "/run-folder", "--out", "/out/score.json"], check=True)
        a.out.write_bytes((Path(tmp) / "out/score.json").read_bytes())
