"""`medomni bench` on a benchmark in the Core's form: a made-up native one with two arms, in a private folder. No Docker."""
import json
import shutil
from pathlib import Path

import pytest

from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load
from medomni.pipeline.evaluate import data, protocol
from medomni.pipeline.evaluate.cli import group
from medomni.pipeline.evaluate.protocol import build as building
from medomni.pipeline.evaluate.protocol import recipes
from medomni.pipeline.evaluate.protocol import run as running
from medomni.pipeline.evaluate.protocol import score as scoring
from medomni.pipeline.evaluate.protocol.spec import Built, Run, RunFolder, Score, write_json
from medomni.pipeline.families.dummy.datasets import MARKER

FILES = {
    "benchmarks/toy/benchmark.toml": """
protocol = 2
kind = "native"
name = "toy"
version = "1.0"
title = "Toy"
authors = "Nobody"
license = "MIT"
measure = "share right"
[sets.full]
about = "three patients, with and without a hint"
tasks = 3
[[data]]
name = "ward"
version = "2.0"
get = "Ask the ward."
""",
    "benchmarks/toy/builder.py": '''
import json
from medomni.core.protocol import BuiltTask, TaskBuilder

CLOSED = "[environment]\\nnetwork_mode = 'no-network'\\n"

class Toy(TaskBuilder):
    name, version = "toy", "1"

    def build(self, out):
        for arm in ("hint", "no-hint"):
            for n, ill in enumerate(json.loads((self.data / "ward/patients.json").read_text()), 1):
                task = out / "tasks" / arm / f"p{n}"
                for name, text in {"instruction.md": f"Is P{n} ill?" + (" Look twice." if arm == "hint" else ""), "task.toml": CLOSED,
                                   "tests/test.sh": "true\\n", "solution/solve.sh": "true\\n"}.items():
                    (task / name).parent.mkdir(parents=True, exist_ok=True)
                    (task / name).write_text(text)
                yield BuiltTask(name=task.name, arm=arm, about={"ill": ill})
''',
    "benchmarks/toy/score.py": '''
from medomni.core.protocol import Score, Scorer

class Share(Scorer):
    def score(self, results):
        assert all(isinstance(r.task.about["ill"], bool) for r in results) and (self.data / "ward/patients.json").is_file()
        return Score(value=sum(r.reward for r in results) / len(results), parts={"ill": None})
''',
    "datasets/ward/dataset.yaml": "description: {version: '2.0'}\n",
    "datasets/ward/policy.yaml": """
dataset: ward
version: "2.0"
license: {id: LicenseRef-Ward, url: "https://example.org/ward"}
access: credentialed
ids: ['WARD-[0-9]{6}']
routes: {local: allow, cloud: deny}
publish: {schema: allow, templates: allow, recipes: allow, id_lists: deny, labels: deny, per_record_derived: deny, samples: deny}
use: {commercial: false}
sources: ["https://example.org/ward"]
""",
}


@pytest.fixture
def toy(tmp_path, monkeypatch):
    private = tmp_path / "private"
    for path, text in FILES.items():
        (private / path).parent.mkdir(parents=True, exist_ok=True)
        (private / path).write_text(text)
    ward = tmp_path / "ward"
    ward.mkdir()
    (ward / "patients.json").write_text("[true, false, true]")
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    workspace.ensure()
    with open(workspace.config_path(), "a") as f:
        f.write(f"private: {private}\n")
    assert data.connect("ward", str(ward), version="2.0") == 0  # a dataset that only a private package names
    monkeypatch.setattr(running, "_harbor", lambda: ("harbor", "0"))
    return private / "benchmarks/toy"


def harbor(reward=1.0, lost=()):
    """Harbor as far as MedOmni sees it: one result.json for each task of the job file."""
    def start(_, args, out: RunFolder):
        import yaml

        for task in yaml.safe_load((out.root / "harbor.yaml").read_text())["tasks"]:
            name = Path(task["path"]).name
            if name in lost:
                continue
            (out.harbor / f"{name}__x").mkdir(parents=True)
            (out.harbor / f"{name}__x/result.json").write_text(json.dumps(
                {"task_id": {"path": task["path"]}, "exception_info": None, "verifier_result": {"rewards": {"reward": reward}}}))
    return start


def test_a_build_leaves_tasks_a_fingerprint_and_its_recipe(toy, tmp_path):
    s = building.build("toy/full")
    card, print_ = load(s.card, Built), recipes.fingerprint(s)
    assert (card.protocol, card.tasks, card.licensed, card.dummy) == (2, 6, ("ward",), False)  # three under each arm
    assert card.tasks_sha256 == print_.sha256 and card.recipe == print_.recipe
    assert recipes.arms(s) == ["hint", "no-hint"] and [p.name for p in s.folders("hint")] == ["p1", "p2", "p3"]
    assert not any("ill\":" in f.read_text() for f in s.tasks.rglob("*") if f.is_file())  # what the scorer knows is in no task
    assert load(building.build("toy/full").card, Built).tasks_sha256 == card.tasks_sha256


def test_a_broken_rule_builds_nothing_and_names_the_rule(toy, capsys):
    (toy / "benchmark.toml").write_text((toy / "benchmark.toml").read_text().replace("tasks = 3", "tasks = 4"))
    assert group(["build", "--set", "toy/full"]) == 1
    assert "All tasks" in capsys.readouterr().err
    assert not protocol.built(workspace.load(), "toy/full").root.exists()


def test_about_must_come_back_as_it_was(toy):
    (toy / "builder.py").write_text((toy / "builder.py").read_text().replace('about={"ill": ill}', 'about={1: ill}'))
    with pytest.raises(protocol.ProtocolError, match="about"):
        building.build("toy/full")


def test_each_arm_is_a_run_and_has_a_score(toy, monkeypatch, capsys):
    s = building.build("toy/full")
    monkeypatch.setattr(running, "_start", harbor())
    assert group(["run", "--set", "toy/full", "--agent", "oracle"]) == 0
    runs = running.runs_of(workspace.load(), "toy/full")
    assert sorted(load(r.card, Run).arm for r in runs) == ["hint", "no-hint"]
    shutil.rmtree(toy)  # a run is scored by the recipe that was built, so the benchmark's folder is not needed
    got = [scoring.score_run(s, r) for r in runs]
    assert [(g.value, g.parts, g.protocol, g.adapter) for g in got] == [(1.0, {"ill": None}, 2, "1.0")] * 2
    assert {g.recipe for g in got} == {recipes.fingerprint(s).recipe} and load(runs[0].score, Score).arm


def test_one_arm_can_be_picked_and_an_unknown_one_is_refused(toy, monkeypatch, capsys):
    building.build("toy/full")
    monkeypatch.setattr(running, "_start", harbor())
    assert group(["run", "--set", "toy/full", "--agent", "oracle", "--arm", "hint"]) == 0
    assert len(running.runs_of(workspace.load(), "toy/full")) == 1
    assert group(["run", "--set", "toy/full", "--agent", "oracle", "--arm", "blind"]) == 1
    assert "no arm 'blind' (it has: hint, no-hint)" in capsys.readouterr().err


def test_our_failure_is_no_score(toy, monkeypatch):
    s = building.build("toy/full")
    monkeypatch.setattr(running, "_start", harbor(lost=("p2",)))
    run = running.run_arms("toy/full", "oracle", ["hint"])[0]
    assert "1 of 3 atom tasks failed on our side (1 not run)" == scoring.score_run(s, run).refused


def test_the_policy_decides_which_agent_may_run(toy, tmp_path):
    building.build("toy/full")
    agent = tmp_path / "far.yaml"
    agent.write_text("kind: agent\nname: far\nmodel: openai/x\nroute: cloud\nsettings: {scaffold: terminus-2, model_served: x, env: {}, max_turns: 3}\n")
    with pytest.raises(protocol.ProtocolError, match="ward's policy denies the cloud route"):
        running.run_arms("toy/full", str(agent))


def test_a_scorer_that_stops_never_quotes_the_data(toy, monkeypatch):
    (toy / "score.py").write_text("from medomni.core.protocol import Scorer\nclass S(Scorer):\n    def score(self, results):\n        raise ValueError('WARD-123456')\n")
    s = building.build("toy/full")
    monkeypatch.setattr(running, "_start", harbor())
    run = running.run_arms("toy/full", "oracle", ["hint"])[0]
    with pytest.raises(protocol.ProtocolError, match="the scorer stopped: ValueError at score.py:4") as e:
        scoring.score_run(s, run)
    assert "WARD" not in str(e.value)


def test_check_runs_the_eight_rules_then_the_fixed_agents_it_can(toy, monkeypatch, capsys):
    building.build("toy/full")
    monkeypatch.setattr(running, "_start", lambda h, args, out: harbor(float(load(out.card, Run).agent == "oracle"))(h, args, out))
    assert group(["check", "--set", "toy/full"]) == 0
    said = capsys.readouterr().out
    assert "the eight rules pass on 6 tasks" in said and "so not checked: wrong, broken" in said
    assert said.count("the fixed agents score as expected") == 2
    monkeypatch.setattr(running, "_start", harbor(1.0))  # a score that giving up wins too
    assert group(["check", "--set", "toy/full"]) == 1


def test_a_dummy_copy_labels_the_set_and_the_score(toy, tmp_path, monkeypatch, capsys):
    (tmp_path / "ward" / MARKER).write_text("made up")
    s = building.build("toy/full")
    monkeypatch.setattr(running, "_start", harbor())
    run = running.run_arms("toy/full", "oracle", ["hint"])[0]
    assert load(s.card, Built).dummy and scoring.score_run(s, run).dummy
    assert group(["score", "--set", "toy/full"]) == 0
    assert "dummy test" in capsys.readouterr().out


def test_parity_needs_an_authors_version(toy, capsys):
    building.build("toy/full")
    assert group(["parity", "--set", "toy/full"]) == 1
    assert "nothing says how to compare it" in capsys.readouterr().err


def test_what_is_not_there_is_said(toy, capsys):
    assert group(["build", "--set", "toy/half"]) == 1
    assert "no task set 'half' (it has: full)" in capsys.readouterr().err
    assert group(["build", "--set", "nothing/full"]) == 1
    assert "no benchmark for nothing/full" in capsys.readouterr().err
    assert group(["build", "--set", "medomni-bench/first-run"]) == 1
    assert "medomni studio task build --set medomni-bench/first-run" in capsys.readouterr().err


def test_every_benchmark_here_is_built_from_its_own_folder():
    for folder in sorted(Path("benchmarks").iterdir()):
        if (folder / "benchmark.yaml").is_file() or [f.name for f in folder.iterdir()] == ["README.md"]:
            continue  # MedOmni-Bench has its own build, and a planned benchmark has none
        from medomni.pipeline import benchmarks

        for name in benchmarks.card(folder).sets:
            assert recipes.find(f"{folder.name}/{name}") == folder.resolve(), folder


def test_a_benchmark_that_only_has_an_adapter_keeps_it():
    assert recipes.find("medhorizon/full") is None and protocol.has_adapter("medhorizon/full")


def test_a_copy_without_its_version_is_refused(toy, tmp_path):
    assert data.connect("ward", str(tmp_path)) == 0
    with pytest.raises(protocol.ProtocolError, match="without a version"):
        building.build("toy/full")


def test_the_second_lab_says_why_it_stopped(toy, monkeypatch, capsys):
    """A builder that fails only under another order of Python's sets, as an error of the machine would."""
    import sys

    file = toy / "builder.py"
    file.write_text(file.read_text().replace("    def build(self, out):\n", "    def build(self, out):\n        import os\n"
                    "        if os.environ.get('PYTHONHASHSEED') == '20261228':\n            raise OSError('WARD-000001')\n"))
    assert not recipes.rules("toy/full", toy, workspace.load(), sys.stdout)
    said = capsys.readouterr().out
    assert "the build in another lab stopped" in said and "OSError" in said and "WARD-" not in said
