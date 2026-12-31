"""Runs the authors' own code for one case, with an answer that is already written in place of their agent.

Their `run_agent` writes the input files, words the question and reads the answer; their `calculate_metrics` scores. The
build, the tests and the score all come through here, so nothing of theirs is written again.
"""
import asyncio
import contextlib
import importlib
import io
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "authors"))
from loguru import logger  # noqa: E402

logger.remove()  # it prints answers


class Written:
    """In place of the authors' agent: notes the question, and gives back what is in `files`."""

    def __init__(self, files=None):
        self.files, self.question, self.work = files, None, None

    async def query(self, prompt, data=None, logs_dir=None, query_id=None):
        self.question, self.work = prompt, Path("agent_working") / query_id
        if self.files is None:
            return ""
        said, saved = self.files / "answer.txt", self.files / "output/solution.json"
        (self.work / "output").mkdir(parents=True, exist_ok=True)
        if saved.is_file():
            (self.work / "output/solution.json").write_bytes(saved.read_bytes())
        return said.read_text(encoding="utf-8", errors="replace") if said.is_file() else ""


class Nothing(dict):
    """Stands in for the signals when an answer is read: the authors' code passes them on and looks at nothing in them."""

    def __getitem__(self, key):
        return dict.__getitem__(self, key) if key == "GT" else Nothing()

    def __hash__(self):
        return 0


def experiment(dataset, task):
    from exp.utils.registry import get_experiment

    if dataset == "cgmacros":  # as released, these tasks pass a fifth argument that their base class does not take
        from exp.cgmacros.base import CGMacrosExperiment as Base

        if not hasattr(Base, "released"):
            Base.released = Base.__init__
            Base.__init__ = lambda self, task, num_test=50, logs_dir=None, agent=None, data_dir=None: self.released(task, num_test, logs_dir, agent)
    importlib.import_module(f"exp.{dataset}.{task}")
    return get_experiment(task)()


def run(exp, data, files=None):
    """The authors' result entry for one case, as their runner would keep it in its JSON file, and the agent it met."""
    exp.agent = Written(files)
    with contextlib.redirect_stdout(io.StringIO()):
        entry = asyncio.run(exp.run_agent(data))
    return json.loads(json.dumps(entry)), exp.agent


def read(exp, truth, files):
    """The same for an answer, without the signals. `files` is laid out as the agent's /workspace."""
    exp.save_data = lambda *a, **k: None
    module = sys.modules[type(exp).__module__]
    if hasattr(module, "get_speaker_metadata"):
        module.get_speaker_metadata = lambda speaker: {}
    return run(exp, Nothing(GT=truth), files)[0]


def measures(exp, entries):
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            return exp.calculate_metrics(entries)
        except Exception as e:  # the authors' runner keeps the error in place of the measures
            return {"error": type(e).__name__}


def headline(found, *order):
    """The measure the authors report: sMAPE after min-max scaling where they compute it, else sMAPE or accuracy."""
    for name in order or ("MINMAX_SMAPE", "SMAPE", "Accuracy"):
        if isinstance(found.get(name), (int, float)) and math.isfinite(found[name]):
            return name, float(found[name])
    return "", None


def alone(exp, entry):
    """One case by itself. Scaling a single number to its own range says nothing, so there it is their plain sMAPE."""
    single = isinstance(entry["GT"], (int, float))
    return headline(measures(exp, [entry]), *(("SMAPE", "Accuracy") if single else ("MINMAX_SMAPE", "SMAPE", "Accuracy")))
