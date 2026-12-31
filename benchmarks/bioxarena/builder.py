"""The authors' tasks as cases: the public training rows, a held-out split, and their own grader for that task.

The real test labels are private and scored on CodaBench, so the held-out rows are cut from the authors' public
train.csv with a fixed seed. A score from this benchmark is therefore not comparable with their leaderboard, and
`parts` says so.

What differs between tasks is the data, the answers and the grader, so each is a file of the case. The authors' code
is not copied into this folder: `benchmark.toml` fetches it by a pinned URL and hash.
"""
import csv
import io
import json
import random

from medomni.pipeline.construct.templates import Case, TemplateBuilder

SEED = 20261216
HOLDOUT = 0.2
#: domain, task, id column, input columns, label columns
TASKS = [
    ("chemical-biology", "bace1-binding-affinity", "id", ["smiles"], ["affinity"]),
    ("chemical-biology", "herg-binding-affinity", "id", ["smiles"], ["affinity"]),
    ("chemical-biology", "tox21-sr-are", "id", ["smiles"], ["label"]),
]
UPSTREAM = ("LICENSE", "tasks/__init__.py", "tasks/utils.py", "evaluation/evaluate_llm_agents.py")


class Tasks(TemplateBuilder):
    name, version = "bioxarena", "1"

    def cases(self):
        code = self.data / "bioxarena-code"
        for domain, task, id_col, inputs, labels in TASKS:
            folder = self.public(domain, task)
            fields, rows = read_csv(folder / "train.csv")
            train, held = split(rows, id_col)
            numbers = [float(r[labels[0]]) for r in train]
            mean = f"{sum(numbers) / len(numbers):.6f}"
            yield Case("task", f"{domain}-{task}",
                       {"description": (folder / "description.md").read_text(encoding="utf-8").rstrip()},
                       shown={"environment/data/train.csv": write_csv(fields, train),
                              "environment/data/test.csv": write_csv([id_col, *inputs], held),
                              "environment/data/sample_submission.csv": write_csv(
                                  [id_col, *labels], [{id_col: r[id_col], **{c: mean for c in labels}} for r in held])},
                       hidden={"tests/answers.csv": write_csv([id_col, *labels], held),
                               # the task's own grader reads this to find the authors' grader for its task
                               "tests/meta.json": json.dumps({"domain": domain, "task": task}, sort_keys=True),
                               "solution/truth.csv": write_csv([id_col, *labels], held),
                               "solution/solve.sh": SOLVE, "solution/broken.sh": BROKEN,
                               "solution/wrong.sh": wrong_script(id_col, labels, task),
                               **{f"tests/upstream/{rel}": code / rel for rel in (*UPSTREAM, f"tasks/{domain}/{task}/grade.py")}},
                       about={"domain": domain, "task": task})

    def public(self, domain, task):
        for found in (self.data / "bioxarena-data").rglob(f"{domain}/{task}/public"):
            if (found / "train.csv").is_file():
                return found
        raise ValueError(f"{domain}/{task}: no bioxarena-data/<...>/{domain}/{task}/public/train.csv. See benchmark.toml.")


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        rows = csv.DictReader(fh)
        return rows.fieldnames, list(rows)


def write_csv(fields, rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({k: row[k] for k in fields})
    return out.getvalue()


def split(rows, id_col):
    rows = sorted(rows, key=lambda r: (len(r[id_col]), r[id_col]))
    picked = set(random.Random(SEED).sample(range(len(rows)), max(2, round(len(rows) * HOLDOUT))))
    return [r for i, r in enumerate(rows) if i not in picked], [r for i, r in enumerate(rows) if i in picked]


SOLVE = ("#!/bin/bash\ncp /solution/truth.csv /workspace/submission.csv\n"
         "echo '# oracle: the held-out answers' > /workspace/solution.py\n"
         "echo '{\"agent\": \"oracle\"}' > /workspace/metrics.json\n")
BROKEN = ("#!/bin/bash\nprintf 'not_id,junk\\n1,x\\n2,y\\n' > /workspace/submission.csv\n"
          "echo '# control: a malformed answer' > /workspace/solution.py\n")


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
