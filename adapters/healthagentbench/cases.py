"""The authors' own Harbor tasks, taken from your clone and left as they are.

Nothing is converted here. Each of their task folders becomes one case: the instruction and the whole task.toml are
values, and `environment/`, `tests/` and `solution/` are copied across file for file. The authors ship each error kind
twice, plain and hard, so those are the two templates and the error kind is the case. Their README and `authoring/`
folder are left behind, because a case may bring nothing but a task's own parts.

The one thing added is the two fixed agents the authors do not ship: a wrong answer and a broken one.
"""
import argparse
import json
import shutil
from pathlib import Path

TASKS = ("ehr_data_quality_task_combined", "ehr_data_quality_task_combined_hard",
         "ehr_data_quality_task_demographic_conflict", "ehr_data_quality_task_demographic_conflict_hard",
         "ehr_data_quality_task_impossible_value", "ehr_data_quality_task_impossible_value_hard",
         "ehr_data_quality_task_inconsistency", "ehr_data_quality_task_inconsistency_hard")
PARTS = ("environment", "tests", "solution")

#: A well-formed answer that flags rows the authors' labels do not list.
WRONG = """#!/bin/bash
set -euo pipefail
mkdir -p /workspace/submission
python - <<'EOF'
import csv
rows = [["table", "row_id", "error_family"]]
rows += [["patients", f"made-up-{n:04d}", "impossible_value"] for n in range(50)]
with open('/workspace/submission/flagged_rows.csv', 'w', newline='') as fh:
    csv.writer(fh, lineterminator='\\n').writerows(rows)
EOF
"""
BROKEN = """#!/bin/bash
set -euo pipefail
mkdir -p /workspace/submission
printf 'this is not a csv\\x00\\n' > /workspace/submission/flagged_rows.csv
"""

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
clone = a.data / "healthagentbench" / "tasks"

with open(a.out / "cases.jsonl", "w", encoding="utf-8") as out:
    for task in TASKS:
        folder = clone / task
        if not (folder / "task.toml").is_file():
            raise SystemExit(f"{folder}: is the healthagentbench clone at the commit in adapter.toml?")
        kind = task.removeprefix("ehr_data_quality_task_")
        template = "hard" if kind.endswith("_hard") else "plain"
        case = kind.removesuffix("_hard").replace("_", "-")
        out.write(json.dumps({"template": template, "case": case,
                              "values": {"instruction": (folder / "instruction.md").read_text(encoding="utf-8").rstrip(),
                                         "task_toml": (folder / "task.toml").read_text(encoding="utf-8").rstrip()}},
                             ensure_ascii=False) + "\n")
        files = a.out / "files" / f"{template}-{case}"
        for part in PARTS:
            if (folder / part).is_dir():
                shutil.copytree(folder / part, files / part)
        (files / "solution/wrong.sh").write_text(WRONG)
        (files / "solution/broken.sh").write_text(BROKEN)
