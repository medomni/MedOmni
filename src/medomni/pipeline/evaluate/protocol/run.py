"""`medomni bench run` and `resume` on a set that `medomni bench build` made. The only file here that knows Harbor."""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from importlib.resources import files
from pathlib import Path

import yaml

from medomni.pipeline.evaluate.runs import load_agent, routes
from medomni.pipeline.evaluate.runs.harbor import agent_block
from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load, load_lines
from medomni.pipeline.evaluate.protocol.spec import (Built, BuiltFolder, Case, Judged, Result, Run, RunFolder,
                                                     write_json, write_lines)

from . import ProtocolError, built, judge, recipes

#: Agents with no model. They test the benchmark, not an agent: the right answer, no answer, a wrong one, a broken one.
FIXED = ("oracle", "nop", "wrong", "broken")


def _agent(name: str):
    """(name, model, route, Harbor's agent block)"""
    if name in ("oracle", "nop"):
        return name, None, "local", {"name": name}
    if name in FIXED:
        return name, None, "local", {"import_path": "fixed_agent:FixedAgent", "kwargs": {"mode": name}}
    config = load_agent(name)
    if config.runner == "replay":
        raise ProtocolError(f"{name} answers MedOmni-Bench's tasks only; use one of {', '.join(FIXED)}")
    return config.name, config.model, config.route, agent_block(config)


def _harbor() -> tuple[str, str]:
    path = shutil.which("harbor")
    if path is None:
        raise ProtocolError("the `harbor` command isn't installed here: `pip install harbor`, on Python 3.12 or later, "
                            "and make sure Docker is running")
    return path, subprocess.run([path, "--version"], capture_output=True, text=True).stdout.strip() or "unknown"


def _outcome(trial: Path) -> tuple[str, dict]:
    """One Harbor trial as (atom task, how it ended)."""
    r = json.loads((trial / "result.json").read_text(encoding="utf-8"))
    task = r["task_id"]
    task = Path(task["path"] if isinstance(task, dict) else task).name
    error, rewards = r.get("exception_info"), (r.get("verifier_result") or {}).get("rewards")
    kind = (error or {}).get("exception_type")
    if kind == "AgentTimeoutError":
        end = {"status": "out_of_time"}
    elif kind:
        end = {"status": "failed", "why": kind}
    elif rewards is None:
        end = {"status": "failed", "why": "no reward"}
    else:
        end = {"status": "graded"}
    return task, {**end, "rewards": None if rewards is None else {k: float(v) for k, v in rewards.items()}}


def results(task_set: BuiltFolder, run: RunFolder) -> list[Result]:
    """`results.jsonl`: every atom task of the set, whatever happened to it."""
    ended = {}
    for trial in sorted(p for p in run.harbor.iterdir() if (p / "result.json").is_file()) if run.harbor.is_dir() else []:
        task, end = _outcome(trial)
        ended[task] = {**end, "trial": f"{run.harbor.name}/{trial.name}"}
    not_run = {"status": "failed", "why": "not run"}
    if task_set.tasks_file.is_file():
        arm = load(run.card, Run).arm
        rows = [Result(task=t.name, **ended.get(t.name, not_run)) for t in recipes.tasks(task_set) if t.arm == arm]
    else:
        rows = [Result(task=c.task, template=c.template, case=c.case, **ended.get(c.task, not_run)) for c in load_lines(task_set.cases, Case)]
    write_lines(run.results, rows)
    return rows


def _allowed(card: Built, task_set: BuiltFolder, route: str, stream) -> Judged | None:
    """Refuse an agent or a judge that this data may not go to. The set's judge, if it has one."""
    by = judge.judged(card, task_set)
    for who, where in (("agent", route), *((("judge", by.route),) if by else ())):
        refused, conditions = routes.check_datasets(card.licensed, where)
        if refused:
            raise ProtocolError(f"nothing ran, because of the {who}:\n  " + "\n  ".join(refused))
        for c in conditions:
            print(f"condition for the {who}: {c}", file=stream)
    if by:
        print(f"LLM as judge: {by.model}, {by.route}. Each task it scores is a call you may pay for", file=stream)
    return by


def run_arms(ref: str, agent_name: str, arms: list[str] | None = None, jobs: int | None = None, ws=None, stream=None) -> list[RunFolder]:
    """One run for each arm that is asked for, or for every arm the set was built under. A set without arms gives one."""
    ws = ws or workspace.load()
    task_set = built(ws, ref)
    have = recipes.arms(task_set) if task_set.tasks_file.is_file() else [None]
    unknown = [a for a in arms or () if a not in have]
    if unknown:
        raise ProtocolError(f"{ref} has no arm '{unknown[0]}' (it has: {', '.join(have)})" if have != [None] else f"{ref} has no arms")
    return [run(ref, agent_name, jobs, ws, stream, arm) for arm in dict.fromkeys(arms or have)]


def run(ref: str, agent_name: str, jobs: int | None = None, ws=None, stream=None, arm: str | None = None) -> RunFolder:
    stream = stream or sys.stdout
    os.umask(0o077)
    ws = ws or workspace.load()
    task_set = built(ws, ref)
    if not task_set.card.is_file():
        raise ProtocolError(f"{ref} is not built yet: medomni bench build --set {ref}")
    card = load(task_set.card, Built)
    name, model, route, block = _agent(agent_name)
    by = _allowed(card, task_set, route, stream)
    harbor, version = _harbor()
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = RunFolder(Path(ws.runs) / f"{ref.replace('/', '.')}--{name}--{f'{arm}--' if arm else ''}{stamp}")
    tasks = task_set.folders(arm)
    out.root.mkdir(parents=True)
    write_json(out.card, Run(set=ref, agent=name, model=model, harbor=version, tasks_sha256=card.tasks_sha256, judge=by, arm=arm))
    assets = files("medomni.pipeline.evaluate").joinpath("assets/harbor")
    config = {**yaml.safe_load(assets.joinpath("base.yaml").read_text(encoding="utf-8")), "job_name": out.harbor.name,
              "jobs_dir": str(out.root), "agents": [block], "tasks": [{"path": str(p)} for p in tasks]}
    if jobs:
        config["n_concurrent_trials"] = jobs
    job = out.root / "harbor.yaml"
    job.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    print(f"{out.root.name}: {len(tasks)} atom tasks, started" + (" (dummy test)" if card.dummy else ""), file=stream, flush=True)
    _start(harbor, ["run", "-c", str(job), "-y"], out)
    _report(out, results(task_set, out), stream)
    return out


def resume(name: str, ws=None, stream=None) -> RunFolder:
    """Run again only the atom tasks of a run that failed on our side. What is graded or out of time stays as it is."""
    stream = stream or sys.stdout
    os.umask(0o077)
    ws = ws or workspace.load()
    out = RunFolder(Path(ws.runs) / name)
    if Path(name).name != name or not out.card.is_file():
        raise ProtocolError(f"no run '{name}' under {ws.runs}")
    ran = load(out.card, Run)
    task_set = built(ws, ran.set)
    if not task_set.card.is_file() or load(task_set.card, Built).tasks_sha256 != ran.tasks_sha256:
        raise ProtocolError(f"{ran.set} was built again with other tasks after this run; start a new run")
    by = judge.judged(load(task_set.card, Built), task_set)
    if by != ran.judge:
        raise ProtocolError(f"{name} used another judge: {ran.judge.model}, {ran.judge.route}" if ran.judge else f"{name} used no judge")
    failed = [r for r in results(task_set, out) if r.status == "failed"]
    if not failed:
        print(f"{name}: no atom task failed on our side", file=stream)
        return out
    print(f"{name}: {len(failed)} atom tasks, started again", file=stream, flush=True)
    for r in failed:  # Harbor runs again every task that has no trial
        if r.trial:
            shutil.rmtree(out.root / r.trial)
    out.score.unlink(missing_ok=True)
    _start(_harbor()[0], ["job", "resume", "-p", str(out.harbor)], out)
    _report(out, results(task_set, out), stream)
    return out


def _start(harbor: str, args: list[str], out: RunFolder) -> None:
    assets = files("medomni.pipeline.evaluate").joinpath("assets/harbor")
    with open(out.root / "harbor.log", "a", encoding="utf-8") as log:  # it can quote patient data, so it stays in the run
        subprocess.run([harbor, *args], stdout=log, stderr=subprocess.STDOUT,
                       env={**os.environ, "HARBOR_TELEMETRY": "off", "PYTHONPATH": str(assets)})


def _report(out: RunFolder, rows: list[Result], stream) -> None:
    ended = Counter(f"{r.status} ({r.why})" if r.why else r.status for r in rows)
    print(f"{out.root.name}: " + ", ".join(f"{n} {s}" for s, n in sorted(ended.items())), file=stream)
    if any(r.status == "failed" for r in rows):
        print(f"  run the failed ones again: medomni bench resume --run {out.root.name}", file=stream)


def runs_of(ws, ref: str, agent: str | None = None) -> list[RunFolder]:
    found = [RunFolder(p) for p in sorted(Path(ws.runs).glob(f"{ref.replace('/', '.')}--*")) if (p / "run.json").is_file()]
    return [r for r in found if agent is None or load(r.card, Run).agent == agent]
