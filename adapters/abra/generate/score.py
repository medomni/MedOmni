"""Questions and scores straight from the authors' code, for parity.py. Runs inside Docker; reads and writes JSON.

Their prompt is the one their agents get, without the state of the viewer, which only exists while a task runs.
"""
import json
import sys

sys.path.insert(0, "/repo")
from src.agents.base_agent import BaseAgent  # noqa: E402
from src.controller.benchmark_runner import BenchmarkRunner  # noqa: E402
from src.tasks.base_task import Task  # noqa: E402

said = {"questions": {}, "scores": []}
given = json.load(sys.stdin)
for name, d in given["tasks"].items():
    task = Task(d)
    said["questions"][name] = BaseAgent.build_system_prompt(None, task.task_description, study_uid=task.study_uid, initial_series_uid=task.initial_series_uid or "")
for name, calls, state in given["episodes"]:
    task = Task(given["tasks"][name])
    said["scores"].append(BenchmarkRunner._get_scorer(None, task).score(task, calls, state).to_dict()["aggregate"])
json.dump(said, sys.stdout)
