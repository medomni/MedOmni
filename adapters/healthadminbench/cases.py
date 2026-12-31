"""The authors' 135 tasks as cases: the goal, the patient or claim the browser starts with, and what the scoring code needs.

`right.jsonl` holds one right way through each task, as browser actions. We wrote it from the authors' own step lists and rubrics.
"""
import argparse
import json
import tarfile
from pathlib import Path

ROOT = "health-admin-bench-795605f2678bfdf496a5279ade46eaf8d7f43a16/"
PAYER = {"aetna": "-payer-a", "payer_a": "-payer-a", "anthem": "-payer-b", "payer_b": "-payer-b"}
SMALL = {"worklist": ("emr-easy-1", "emr-easy-10", "emr-easy-16"), "worklist-payer-a": ("emr-medium-3", "emr-hard-5", "emr-hard-10"),
         "worklist-payer-b": ("emr-medium-11", "emr-hard-16", "emr-hard-19"), "dme": ("fax-easy-1", "fax-medium-4", "fax-hard-1"),
         "denials": ("denial-easy-1", "denial-easy-20", "denial-medium-8"), "denials-payer-a": ("denial-medium-1", "denial-hard-1", "denial-hard-14"),
         "denials-payer-b": ("denial-medium-4", "denial-hard-17", "denial-hard-20")}


def template(task):
    """Tasks with the same hints from the authors' prompt builder share a template."""
    kind = {"denial_triage": "denials", "workflow": "dme"}.get(task["challengeType"], "worklist")
    return kind + PAYER.get(task["metadata"].get("payer_portal"), "")


def for_browser(task):
    """The task without its answer key. The authors' loader wants at least one check, so this one checks nothing."""
    keep = ("id", "goal", "website", "difficulty", "challengeType", "config", "possible")
    return {**{k: task[k] for k in keep if k in task}, "metadata": {},
            "evals": [{"type": "jmespath", "description": "none", "query": "success", "expected_value": True, "points": 1}]}


def wrong(task):
    """Open the right record, then decide without looking at it."""
    config = task["config"]
    if "denial_id" not in config:
        notes = "click([dme-tab-notes])" if task["challengeType"] == "workflow" else "click([add-note])"
        return [f"click([patient-link-{config['patient_referral_id']}])", notes, 'fill([note-subject-input], "Note")',
                'fill([note-content-input], "Nothing to add.")', "click([save-note-button])", "click([clear-from-worklist-button])", "done()"]
    completed = ["click([denials-tab-completed])"] if "completed denial" in task["goal"] else []
    return [*completed, f"click([patient-link-{config['denial_id']}])", "click([disposition-select])", "click([disposition-option-no-action-needed-clear])",
            'fill([triage-note-input], "Nothing to add.")', "click([submit-disposition-button])", "done()"]


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
right = {r["id"]: r["actions"] for r in map(json.loads, (Path(__file__).parent / "right.jsonl").read_text().splitlines())}
tasks = {}
with tarfile.open(a.data / "healthadminbench/repo.tar.gz") as repo:
    frozen = json.load(repo.extractfile(ROOT + "leaderboard/task_sets/v3.0.json"))
    for name, row in frozen["tasks"].items():
        tasks[name] = repo.extractfile(ROOT + row["path"]).read()
counts = {}
with open(a.out / "cases.jsonl", "w") as cases:
    for name, text in sorted(tasks.items()):
        task = json.loads(text)
        kind = template(task)
        if a.set == "small" and name not in SMALL[kind]:
            continue
        cases.write(json.dumps({"template": kind, "case": name, "values": {"goal": task["goal"]}}) + "\n")
        files = a.out / "files" / f"{kind}-{name}"
        for part in ("tests", "environment/browser", "solution"):
            (files / part).mkdir(parents=True)
        (files / "tests/task.json").write_bytes(text)
        (files / "environment/browser/task.json").write_text(json.dumps(for_browser(task), sort_keys=True))
        (files / "solution/right.txt").write_text("\n".join(right[name]) + "\n")
        (files / "solution/wrong.txt").write_text("\n".join(wrong(task)) + "\n")
        counts[f"{kind}-{name}"] = len(task["evals"])
(a.out / "score/subtasks.json").write_text(json.dumps(counts, sort_keys=True))
