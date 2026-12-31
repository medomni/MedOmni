"""ABRA's tasks as cases. The authors' own generator writes the tasks; here each one is matched to its template."""
import argparse
import json
import os
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import answers
import authors
import fetch
from names import KINDS, case_of, kind

HERE = Path(__file__).resolve().parent
BLANK = re.compile(r"\{\{([a-z_]+)\}\}")


def link(source, to):
    try:
        os.link(source, to)  # the same file, no second copy
    except OSError:
        shutil.copyfile(source, to)


def values(template, task):
    """What the authors' generator put into this template's blanks, read back from the text it wrote."""
    text = (HERE / "templates" / template / "question.md").read_text().removesuffix("\n")
    seen, parts = set(), []
    for n, part in enumerate(BLANK.split(text)):
        parts.append(re.escape(part) if n % 2 == 0 else f"(?P={part})" if part in seen else f"(?P<{part}>.+?)")
        if n % 2:
            seen.add(part)
    found = re.fullmatch("".join(parts), task["task_description"], re.S)
    if not found:
        raise SystemExit(f"abra: {task['id']} is not worded like the template {template}")
    own = HERE / "templates" / template / "context.md"
    context = BLANK.findall((own if own.is_file() else HERE / "templates/common/context.md").read_text())
    known = {"study_uid": task["study_uid"], "series_uid": task.get("initial_series_uid")}
    if ("series_uid" in context) != bool(known["series_uid"]):
        raise SystemExit(f"abra: {task['id']} does not start like the template {template}")
    return {**found.groupdict(), **{k: known[k] for k in context}}


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
images = a.data / "abra-images/studies"
rows = fetch.wanted(a.set)
with ThreadPoolExecutor(16) as pool:
    print(f"abra: checking {len(rows)} series", flush=True)
    for row, got in zip(rows, pool.map(lambda r: fetch.digest(images / r["study"] / r["series"]), rows)):
        if got != row["sha256"]:
            raise SystemExit(f"abra: series {row['series']} is missing or changed. Get it: python fetch.py <folder> {a.set}")
tasks, tools = authors.tasks(a.data)
if a.set == "small":
    tasks = {t: tasks[t] for t in (HERE / "small.txt").read_text().split()}
by_study = {}
for r in rows:
    by_study.setdefault(r["study"], []).append(r)
    folder = a.out / "shared/studies" / r["study"] / r["series"]
    folder.mkdir(parents=True)
    for f in (images / r["study"] / r["series"]).glob("*.dcm"):
        link(f, folder / f.name)
tiers = {}
with open(a.out / "cases.jsonl", "w") as cases:
    for name, task in sorted(tasks.items()):
        template = KINDS[kind(name)]
        if json.loads((HERE / "templates" / template / "tools.json").read_text()) != tools[task["task_type"]]:
            raise SystemExit(f"abra: the tools of {template} are not the authors'")
        case = case_of(name)
        cases.write(json.dumps({"template": template, "case": case, "values": values(template, task)}) + "\n")
        files = a.out / "files" / f"{template}-{case}"
        for part in ("environment/desk", "tests", "solution"):
            (files / part).mkdir(parents=True)
        studies = dict.fromkeys(filter(None, (task["study_uid"], task.get("baseline_study_uid"), task.get("vision_probe_study_uid"))))
        series = [{"study": r["study"], "series": r["series"], "modality": r["modality"], "files": int(r["files"])} for s in studies for r in by_study[s]]
        (files / "environment/desk/task.json").write_text(json.dumps(
            {"task": {k: v for k, v in task.items() if k != "expected_outcome"}, "series": series}))  # the desk needs no answers
        (files / "tests/task.json").write_text(json.dumps(task))
        for which, turns in (("right", answers.right(task, series)), ("wrong", answers.wrong(task, series))):
            (files / f"solution/{which}.jsonl").write_text("".join(json.dumps(t) + "\n" for t in turns))
        tiers[f"{template}-{case}"] = task["difficulty"]
(a.out / "score/tiers.json").write_text(json.dumps(tiers))
