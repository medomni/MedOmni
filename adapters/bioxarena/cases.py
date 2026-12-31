"""The authors' tasks as cases: the public training rows, a held-out split, and their own grader for that task.

The real test labels are private and scored on CodaBench, so the held-out rows are cut from the authors' public
train.csv with a fixed seed. A score from this adapter is therefore not comparable with their leaderboard, and
`parts` says so.

What differs between tasks is the data, the answers and the grader, so each is a file of the case. The authors' code
is not copied into this adapter: `adapter.toml` fetches it by a pinned URL and hash.
"""
import argparse
import csv
import json
import random
import shutil
from pathlib import Path

SEED = 20261216
HOLDOUT = 0.2
#: domain, task, id column, input columns, label columns
TASKS = [
    ("chemical-biology", "bace1-binding-affinity", "id", ["smiles"], ["affinity"]),
    ("chemical-biology", "herg-binding-affinity", "id", ["smiles"], ["affinity"]),
    ("chemical-biology", "tox21-sr-are", "id", ["smiles"], ["label"]),
]

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
CODE = a.data / "bioxarena-code"


def public(domain, task):
    for found in (a.data / "bioxarena-data").rglob(f"{domain}/{task}/public"):
        if (found / "train.csv").is_file():
            return found
    raise SystemExit(f"{domain}/{task}: no bioxarena-data/<...>/{domain}/{task}/public/train.csv. See adapter.toml.")


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        rows = csv.DictReader(fh)
        return rows.fieldnames, list(rows)


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        out = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        for row in rows:
            out.writerow({k: row[k] for k in fields})


def split(rows, id_col):
    rows = sorted(rows, key=lambda r: (len(r[id_col]), r[id_col]))
    picked = set(random.Random(SEED).sample(range(len(rows)), max(2, round(len(rows) * HOLDOUT))))
    return [r for i, r in enumerate(rows) if i not in picked], [r for i, r in enumerate(rows) if i in picked]


def wrong_script(id_col, labels, task):
    flip = "1 - float(r[c])" if task == "tox21-sr-are" else "-float(r[c])"
    return f"""#!/bin/bash
python - <<'EOF'
import csv
rows = list(csv.DictReader(open('/solution/truth.csv')))
with open('/workspace/submission.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames={[id_col, *labels]!r}, lineterminator='\\n')
    w.writeheader()
    for r in rows:
        w.writerow({{{id_col!r}: r[{id_col!r}], **{{c: {flip} for c in {labels!r}}}}})
EOF
echo '# control: well-formed, as wrong as it can be' > /workspace/solution.py
echo '{{"agent": "wrong"}}' > /workspace/metrics.json
"""


with open(a.out / "cases.jsonl", "w", encoding="utf-8") as out:
    for domain, task, id_col, inputs, labels in TASKS:
        folder = public(domain, task)
        fields, rows = read_csv(folder / "train.csv")
        train, held = split(rows, id_col)
        case = f"{domain}-{task}"
        description = (folder / "description.md").read_text(encoding="utf-8").rstrip()
        out.write(json.dumps({"template": "task", "case": case,
                              "values": {"description": description}}, ensure_ascii=False) + "\n")

        files = a.out / "files" / f"task-{case}"
        write_csv(files / "environment/data/train.csv", fields, train)
        write_csv(files / "environment/data/test.csv", [id_col, *inputs], held)
        numbers = [float(r[labels[0]]) for r in train]
        mean = f"{sum(numbers) / len(numbers):.6f}"
        write_csv(files / "environment/data/sample_submission.csv", [id_col, *labels],
                  [{id_col: r[id_col], **{c: mean for c in labels}} for r in held])

        write_csv(files / "tests/answers.csv", [id_col, *labels], held)
        (files / "tests/meta.json").write_text(json.dumps({"domain": domain, "task": task}, sort_keys=True))
        for rel in ("LICENSE", "tasks/__init__.py", "tasks/utils.py", "evaluation/evaluate_llm_agents.py",
                    f"tasks/{domain}/{task}/grade.py"):
            (files / "tests/upstream" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(CODE / rel, files / "tests/upstream" / rel)

        write_csv(files / "solution/truth.csv", [id_col, *labels], held)
        (files / "solution/solve.sh").write_text("#!/bin/bash\ncp /solution/truth.csv /workspace/submission.csv\n"
                                                 "echo '# oracle: the held-out answers' > /workspace/solution.py\n"
                                                 "echo '{\"agent\": \"oracle\"}' > /workspace/metrics.json\n")
        (files / "solution/wrong.sh").write_text(wrong_script(id_col, labels, task))
        (files / "solution/broken.sh").write_text("#!/bin/bash\nprintf 'not_id,junk\\n1,x\\n2,y\\n' > /workspace/submission.csv\n"
                                                  "echo '# control: a malformed answer' > /workspace/solution.py\n")
