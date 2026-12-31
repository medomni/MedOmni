"""Run built tasks in Harbor, and read how each one ended. The only file of the Pipeline that knows Harbor.

Harbor is used as it is: MedOmni writes its job file, starts it, and reads its result files.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path

import yaml

from medomni.core.protocol import BuiltTask, Result

#: Agents with no model. "oracle" is Harbor's own, and runs solution/solve.sh; the others run solution/<name>.sh.
FIXED = ("oracle", "nop", "wrong", "broken")


class RunError(RuntimeError):
    """The run failed on our side, so there is no result to score."""


def run(tasks: dict[Path, BuiltTask], agent: str, out: Path, jobs: int = 4) -> list[Result]:
    """Run each task folder with one fixed agent. `out` gets Harbor's files, which may quote the data.

    A task that failed on our side, such as a container that didn't start, stops with RunError: our mistake must never
    look like an agent's wrong answer.
    """
    harbor = shutil.which("harbor")
    if harbor is None:
        raise RunError("the `harbor` command isn't installed here")
    assets = files("medomni.pipeline.evaluate").joinpath("assets/harbor")
    block = {"name": agent} if agent in ("oracle", "nop") else {"import_path": "fixed_agent:FixedAgent", "kwargs": {"mode": agent}}
    config = {**yaml.safe_load(assets.joinpath("base.yaml").read_text(encoding="utf-8")), "job_name": "harbor", "jobs_dir": str(out),
              "agents": [block], "tasks": [{"path": str(p)} for p in sorted(tasks)], "n_concurrent_trials": jobs}
    out.mkdir(parents=True)
    (out / "harbor.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    with open(out / "harbor.log", "a", encoding="utf-8") as log:
        subprocess.run([harbor, "run", "-c", str(out / "harbor.yaml"), "-y"], stdout=log, stderr=subprocess.STDOUT,
                       env={**os.environ, "HARBOR_TELEMETRY": "off", "PYTHONPATH": str(assets)})
    return results(tasks, out / "harbor")


def results(tasks: dict[Path, BuiltTask], job: Path) -> list[Result]:
    by_name, found = {p.name: t for p, t in tasks.items()}, {}
    for trial in sorted(p for p in job.iterdir() if (p / "result.json").is_file()) if job.is_dir() else []:
        r = json.loads((trial / "result.json").read_text(encoding="utf-8"))
        task = r["task_id"]
        name = Path(task["path"] if isinstance(task, dict) else task).name
        kind, rewards = (r.get("exception_info") or {}).get("exception_type"), (r.get("verifier_result") or {}).get("rewards")
        if kind and kind != "AgentTimeoutError" or rewards is None and not kind:
            raise RunError(f"{name} failed on our side: {kind or 'no reward'}")
        found[name] = Result(task=by_name[name], finished=kind is None, rewards={k: float(v) for k, v in (rewards or {}).items()}, folder=trial)
    missing = sorted(set(by_name) - set(found))
    if missing:
        raise RunError(f"{len(missing)} tasks were not run, such as {missing[0]}")
    return [found[n] for n in sorted(found)]
