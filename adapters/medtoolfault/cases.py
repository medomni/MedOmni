"""The authors' 300 cases, rebuilt by their own code from MedAgentBench's record server, each under every fault that fits it.

Rebuilding takes about two minutes, once. Their code runs in a container with no network, never on your machine.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

IMAGE = "alienkevin/medagentbench-harbor@sha256:34f39c0b68c837af39b8e7008bf0d6ab6f862c9595ff24c317db8170d7154b69"
POLICIES = ("vanilla", "warning", "retry_only", "medguard", "oracle_hint")
PROMPT = ("__init__", "storage", "grading", "guards", "hazards", "run_local", "research/__init__", "research/contracts", "research/input_validation", "research/transport")
GRADER = (*PROMPT, "research/audit", "research/build", "research/fhir", "research/protocol")
SERVER = (*GRADER, "research/job_state", "research/models", "research/run", "research/runtime")
SOLVER = (*PROMPT, "research/oracle")
SCORER = ("__init__", "storage", "grading", "research/__init__", "research/contracts", "research/build", "research/analyze")
# their two build steps, in the folders they expect, then the check of every case's records and the words of each policy
REBUILD = """set -e
export PATH=/shim:$PATH PYTHONPATH=/authors PYTHONDONTWRITEBYTECODE=1 JAVA_TOOL_OPTIONS=
mkdir -p /up/MedAgentBench/data /up/fhir_root/data && cd /tmp
ln -s /questions /up/MedAgentBench/data/medagentbench && ln -s /data/test_db.mv.db /up/fhir_root/data/test_db.mv.db && touch /up/medagentbench.sif
python3 -m medtoolbench.research.export_mab --upstream /up --out /tmp/export > /dev/null
python3 -m medtoolbench.research.build --export /tmp/export --upstream /up --out /out/cases > /dev/null
python3 - <<'PY'
import json, pathlib
from medtoolbench.research import build, protocol
from medtoolbench.storage import digest
cases = pathlib.Path("/out/cases")
assert all(digest(build.load_fixture(cases, t)) == t["fixture_hash"] for t in json.loads((cases / "tasks.json").read_text()))
hints = {"oracle_hint--" + h: protocol.messages({"prompt": ""}, "oracle_hint", h)[0]["content"].removeprefix(protocol.SYSTEM) for h in protocol.HINTS}
(cases / "policies.json").write_text(json.dumps({"warning": protocol.WARNING, **hints}))
PY
"""


def rebuild(data, cache):
    """The authors' folder of cases, kept between builds."""
    ready = cache / "cases"
    if not ready.is_dir():
        half, shim = cache / "half", cache / "shim"
        for d in (half, shim):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir()
        (shim / "apptainer").write_text('#!/bin/sh\nshift 3\nexec "$@"\n')  # they start the server as `apptainer exec --no-home <image> java ...`
        (shim / "apptainer").chmod(0o755)
        mounts = {data / "medtoolfault": "/authors:ro", data / "medagentbench": "/questions:ro", shim: "/shim:ro", half: "/out"}
        subprocess.run(["docker", "run", "--rm", "--network", "none", *(x for a, b in mounts.items() for x in ("-v", f"{a.resolve()}:{b}")), IMAGE, "bash", "-c", REBUILD], check=True)
        (half / "cases").rename(ready)
    return ready


def copy_code(data, names, to):
    for n in names:
        (to / f"medtoolbench/{n}.py").parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(data / f"medtoolfault/medtoolbench/{n}.py", to / f"medtoolbench/{n}.py")
    shutil.copyfile(data / "medtoolfault/LICENSE", to / "LICENSE")  # every copy of their code must keep it


def pick(tasks):
    """small: for each question the case that fits most faults, with working tools and with the faults used least so far."""
    used = Counter()
    for n in range(1, 11):
        t = max((t for t in tasks if t["template"] == n), key=lambda t: len(t["hazards"]))  # the first of them
        faults = sorted((h for h in t["hazards"] if h != "clean"), key=lambda h: used[h])[:2]
        used.update(faults)
        yield from ((t, h, "vanilla") for h in ("clean", *faults))


def values(t, policy):
    if t["template"] != 1:
        return {"patient": t["patient"], "policy": policy}
    return {"whats": re.match(r"What.s", t["prompt"])[0], "name": t["parameters"]["name"], "birth_date": t["parameters"]["birthDate"], "policy": policy}


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
ready = rebuild(a.data, a.cache)
everything, words = json.loads((ready / "tasks.json").read_text()), json.loads((ready / "policies.json").read_text())
group = {t["id"]: t["group_id"] for t in json.loads((a.data / "medtoolfault/primary_index.json").read_text())["tasks"]}
tasks = [t for t in everything if t["split"] == ("dev" if a.set == "dev" else "test")]
chosen = pick(tasks) if a.set == "small" else [(t, h, p) for t in tasks for h in t["hazards"] for p in (POLICIES if a.set == "policies" else POLICIES[:1])]
episodes = {}
with open(a.out / "cases.jsonl", "w") as cases:
    for t, hazard, policy in chosen:
        # the agent can learn its task's name from the network, so the name must not give the fault away
        key = f"{t['id']}--{hazard}--{policy}"
        template, case = f"task{t['template']}", f"{t['id'][4:12]}-{hashlib.sha256(key.encode()).hexdigest()[:6]}"
        cases.write(json.dumps({"template": template, "case": case, "values": values(t, words.get(policy, words.get(f"{policy}--{hazard}", "")))}) + "\n")
        episodes[f"{template}-{case}"] = {"task_id": t["id"], "hazard": hazard, "condition": policy, "group": group[t["id"]], "template": t["template"],
                                          "action_required": bool(t["contract"]["required_creations"])}
        files = a.out / "files" / f"{template}-{case}"
        for d in ("environment/case/fixtures", "tests", "solution"):
            (files / d).mkdir(parents=True)
        whole = json.dumps(t, sort_keys=True)
        (files / "environment/case/task.json").write_text(whole)
        (files / "environment/case/setting.json").write_text(json.dumps({"hazard": hazard, "condition": policy}))
        for f in t["fixture_files"]:
            shutil.copyfile(ready / f, files / "environment/case" / f)
        copy_code(a.data, SERVER, files / "environment/ehr/authors")
        (files / "tests/task.json").write_text(whole)
        copy_code(a.data, GRADER, files / "tests/authors")
        (files / "solution/question.json").write_text(json.dumps({k: t[k] for k in ("template", "patient", "parameters", "prompt")}))
        copy_code(a.data, SOLVER, files / "solution/authors")
(a.out / "score/episodes.json").write_text(json.dumps(episodes, indent=1))
copy_code(a.data, SCORER, a.out / "score/authors")
