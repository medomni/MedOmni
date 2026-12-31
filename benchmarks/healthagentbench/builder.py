"""The authors' own Harbor tasks, taken from your clone and left as they are.

Nothing is converted here. Each of their task folders becomes one case: the instruction and the whole task.toml are
values, and `environment/`, `tests/` and `solution/` are copied across file for file. The authors ship each error kind
twice, plain and hard, so those are the two templates and the error kind is the case. Their README and `authoring/`
folder are left behind, because a case may bring nothing but a task's own parts.

The one thing added is the two fixed agents the authors do not ship: a wrong answer and a broken one.

A task whose files are empty in your clone stops the build: the agent would be given a task with nothing in it.
"""
from medomni.pipeline.construct.templates import Case, TemplateBuilder

TASKS = ("ehr_data_quality_task_combined", "ehr_data_quality_task_combined_hard",
         "ehr_data_quality_task_demographic_conflict", "ehr_data_quality_task_demographic_conflict_hard",
         "ehr_data_quality_task_impossible_value", "ehr_data_quality_task_impossible_value_hard",
         "ehr_data_quality_task_inconsistency", "ehr_data_quality_task_inconsistency_hard")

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


class AuthorsTasks(TemplateBuilder):
    name, version = "healthagentbench", "1"

    def cases(self):
        clone = self.data / "healthagentbench/tasks"
        for task in TASKS:
            folder = clone / task
            if not (folder / "task.toml").is_file():
                raise ValueError(f"{task}: is the healthagentbench clone at the commit in benchmark.toml?")
            # The authors' finished task is copied, so an empty file in the clone would give an empty task that
            # looks built. A copy of the clone with nothing in it must stop the build, not produce eight tasks.
            empty = [f.name for f in sorted(folder.rglob("*")) if f.is_file() and f.stat().st_size == 0]
            if empty:
                raise ValueError(f"{task}: {len(empty)} file(s) of the authors' task are empty, such as {empty[0]}")
            kind = task.removeprefix("ehr_data_quality_task_")
            template = "hard" if kind.endswith("_hard") else "plain"
            own = {part: folder / part for part in ("environment", "tests", "solution") if (folder / part).is_dir()}
            yield Case(template, kind.removesuffix("_hard").replace("_", "-"),
                       {"instruction": (folder / "instruction.md").read_text(encoding="utf-8").rstrip(),
                        "task_toml": (folder / "task.toml").read_text(encoding="utf-8").rstrip()},
                       shown={k: v for k, v in own.items() if k == "environment"},
                       hidden={**{k: v for k, v in own.items() if k != "environment"},
                               "solution/wrong.sh": WRONG, "solution/broken.sh": BROKEN})
