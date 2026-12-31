"""The benchmark protocol on a made-up benchmark: two questions, three patients, one script per half. No Docker."""
import json
import shutil
from pathlib import Path

import pytest

from medomni.pipeline.evaluate import protocol
from medomni.pipeline.evaluate.protocol import build as building
from medomni.pipeline.evaluate.protocol import score as scoring
from medomni.pipeline.evaluate.protocol.run import results
from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load, load_lines
from medomni.pipeline.evaluate.protocol.spec import Adapter, AdapterFolder, Built, Result, Run, RunFolder, Score, write_json

CARD = """
name = "toy"
version = "1.0"
title = "Toy"
authors = "Nobody"
paper = "none"
source = "none"
license = "MIT"
measure = "share right"
[sets]
full = "everything"
[[data]]
name = "ward"
version = "2.0"
get = "Ask the ward."
"""
CASES = """
import argparse, json
from pathlib import Path
ap = argparse.ArgumentParser()
for x in ("--data", "--set", "--out", "--cache"): ap.add_argument(x)
a = ap.parse_args()
assert sorted(p.name for p in Path(a.data).iterdir()) == ["ward"]  # only what the adapter declared
out = Path(a.out)
with open(out / "cases.jsonl", "w") as f:
    for n, (age, ill) in enumerate(json.loads((Path(a.data) / "ward/patients.json").read_text()), 1):
        for template in ("age", "ill"):
            f.write(json.dumps({"template": template, "case": f"p{n}", "values": {"patient": f"P{n}"}}) + "\\n")
            tests = out / "files" / f"{template}-p{n}" / "tests"
            tests.mkdir(parents=True)
            (tests / "truth.txt").write_text(str(age if template == "age" else ill))
"""
SCORE = """
import argparse, json
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--run"); ap.add_argument("--out"); a = ap.parse_args()
rows = [json.loads(x) for x in (Path(a.run) / "results.jsonl").read_text().splitlines()]
Path(a.out).write_text(json.dumps({"value": sum(r["rewards"]["reward"] if r["status"] == "graded" else 0 for r in rows) / len(rows)}))
"""


@pytest.fixture
def toy(tmp_path, monkeypatch):
    root = tmp_path / "adapters/toy"
    for path, text in {"adapter.toml": CARD, "cases.py": CASES, "score.py": SCORE,
                       "templates/common/instruction.md": "About {{patient}}. {{question.md}}\n",
                       "templates/common/task.toml": "version = '1.0'\n[environment]\nnetwork_mode = 'no-network'\n",
                       "templates/common/environment/Dockerfile": "FROM scratch\n",
                       "templates/common/tests/test.sh": "grade {{not a blank}}\n",
                       "templates/age/question.md": "How old?\n", "templates/ill/question.md": "Ill?\n"}.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    ward = tmp_path / "ward"
    ward.mkdir()
    (ward / "patients.json").write_text("[[64, true], [71, false], [58, true]]")
    monkeypatch.setattr(protocol, "adapters", lambda: {"toy": AdapterFolder(root)})
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    workspace.ensure()
    from medomni.pipeline.evaluate import data

    assert data.connect("ward", str(ward), version="2.0") == 0
    return root


def _run(task_set, name="agent", reward=1.0, leave_out=(), error=None) -> RunFolder:
    """A run as Harbor leaves it: one result.json per trial."""
    run = RunFolder(Path(workspace.load().runs) / f"toy.full--{name}--1")
    for t in sorted(task_set.tasks.iterdir()):
        if t.name in leave_out:
            continue
        trial = run.harbor / f"{t.name}__x"
        trial.mkdir(parents=True)
        (trial / "result.json").write_text(json.dumps({
            "task_id": {"path": str(t)}, "exception_info": {"exception_type": error} if error else None,
            "verifier_result": None if error else {"rewards": {"reward": reward}}}))
    write_json(run.card, Run(set="toy/full", agent=name, harbor="0", tasks_sha256=load(task_set.card, Built).tasks_sha256))
    results(task_set, run)
    return run


def test_each_case_fills_its_template(toy):
    s = building.build("toy/full")
    assert sorted(p.name for p in s.tasks.iterdir()) == ["age-p1", "age-p2", "age-p3", "ill-p1", "ill-p2", "ill-p3"]
    assert (s.tasks / "age-p2/instruction.md").read_text() == "About P2. How old?\n"
    assert (s.tasks / "ill-p2/tests/truth.txt").read_text() == "False"
    assert (s.tasks / "age-p1/tests/test.sh").read_text() == "grade {{not a blank}}\n"  # blanks are only in the two text files
    card = load(s.card, Built)
    assert (card.protocol, card.tasks, card.data, card.licensed) == (1, 6, {"ward": "2.0"}, ("ward",))
    assert load(building.build("toy/full").card, Built).tasks_sha256 == card.tasks_sha256  # the same data, the same tasks


def test_another_version_or_no_copy_stops_the_build(toy, tmp_path):
    from medomni.pipeline.evaluate import data

    data.connect("ward", str(tmp_path / "ward"), version="1.0")
    with pytest.raises(protocol.ProtocolError, match="needs version 2.0; your copy is connected as 1.0"):
        building.build("toy/full")
    data.connect("ward", str(tmp_path / "ward"))
    with pytest.raises(protocol.ProtocolError, match="no version"):
        building.build("toy/full")


@pytest.mark.parametrize("change, says", [
    (('"values": {"patient": f"P{n}"}', '"values": {}'), "blanks are .*patient"),
    (('"truth.txt"', '"test.sh"'), "may not bring tests/test.sh"),
    (('"case": f"p{n}"', '"case": "p1"'), "same atom task"),
    (('("age", "ill")', '("age", "weight")'), "no template 'weight'"),
    (('import argparse', 'raise SystemExit(3); import argparse'), "ended with code 3"),
])
def test_a_wrong_case_list_stops_the_build(toy, change, says, capfd):
    (toy / "cases.py").write_text(CASES.replace(*change).replace("parents=True)", "parents=True, exist_ok=True)"))
    with pytest.raises(protocol.ProtocolError, match=says):
        building.build("toy/full")
    built = protocol.built(workspace.load(), "toy/full").root
    assert not built.exists() and not [p for p in built.parent.iterdir() if p.name != ".cache"]  # nothing half-built is left


def test_the_score_needs_no_adapter(toy):
    s = building.build("toy/full")
    run = _run(s)
    for part in ("adapter.toml", "cases.py", "score.py", "templates"):  # the recipe has done its work
        shutil.rmtree(toy / part) if (toy / part).is_dir() else (toy / part).unlink()
    got = scoring.score_run(s, run)
    assert got.value == 1.0 and load(run.score, Score) == got
    assert "P1" not in run.score.read_text()


def test_our_failures_are_never_a_score(toy):
    s = building.build("toy/full")
    assert "1 of 6 atom tasks failed on our side (1 not run)" == scoring.score_run(s, _run(s, "a", leave_out=("age-p1",))).refused
    assert "6 DockerError" in scoring.score_run(s, _run(s, "b", error="DockerError")).refused
    late = _run(s, "c", error="AgentTimeoutError")
    assert {r.status for r in load_lines(late.results, Result)} == {"out_of_time"}
    assert scoring.score_run(s, late).value == 0  # the agent's own failure, so it counts
    old = _run(s, "d")
    (toy / "templates/age/question.md").write_text("What age?\n")
    assert "built again" in scoring.score_run(building.build("toy/full"), old).refused


def test_resume_runs_only_what_failed(toy, monkeypatch, capsys):
    from medomni.pipeline.evaluate.protocol import run as running

    s = building.build("toy/full")
    r = _run(s)
    lost = next(r.harbor.glob("age-p1__*"))
    good = json.loads((lost / "result.json").read_text())
    (lost / "result.json").write_text(json.dumps({**good, "verifier_result": None, "exception_info": {"exception_type": "RuntimeError"}}))
    results(s, r)
    assert "1 RuntimeError" in scoring.score_run(s, r).refused

    def harbor(_, args, out):
        assert args[:2] == ["job", "resume"] and not lost.exists() and len(list(out.harbor.iterdir())) == 5
        lost.mkdir()
        (lost / "result.json").write_text(json.dumps(good))

    monkeypatch.setattr(running, "_start", harbor)
    monkeypatch.setattr(running, "_harbor", lambda: ("harbor", "0"))
    running.resume(r.root.name)
    assert scoring.score_run(s, r).value == 1
    running.resume(r.root.name)
    assert "no atom task failed" in capsys.readouterr().out
    (toy / "templates/age/question.md").write_text("What age?\n")
    building.build("toy/full")
    with pytest.raises(protocol.ProtocolError, match="built again"):
        running.resume(r.root.name)


@pytest.mark.parametrize("better, values, passes", [
    ("higher", {"oracle": 1.0}, True), ("higher", {"oracle": 0.0, "nop": 1.0}, False),
    ("lower", {"oracle": 0.0, "nop": 0.4, "wrong": 1.0, "broken": None}, True),  # None: the measure has no value for it
    ("lower", {"oracle": 0.0, "nop": 0.0}, False), ("higher", {"oracle": None}, False)])
def test_check_knows_which_way_is_better(toy, monkeypatch, better, values, passes):
    (toy / "adapter.toml").write_text(CARD.replace('measure =', f'better = "{better}"\nmeasure ='))
    (toy / "score.py").write_text("""
import argparse, json
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--run"); ap.add_argument("--out"); a = ap.parse_args()
agent = json.loads((Path(a.run) / "run.json").read_text())["agent"]
value = json.loads((Path(__file__).parent / "truth.json").read_text()).get(agent, 0.5)
Path(a.out).write_text(json.dumps({"value": value, "undefined": "no pairs" if value is None else ""}))
""")  # truth.json: what cases.py puts beside score.py, which no task ever sees
    (toy / "cases.py").write_text(CASES + f"\n(out / 'score/truth.json').write_text(json.dumps({values!r}))\n")
    s = building.build("toy/full")
    monkeypatch.setattr(scoring, "run", lambda ref, agent, *_: _run(s, agent, reward=float(agent == "oracle")))
    assert (scoring.check("toy/full") == 0) is passes


def test_check_names_the_tasks_no_answer_can_win(toy, monkeypatch, capsys):
    s = building.build("toy/full")

    def ran(ref, agent, *_):
        folder = _run(s, agent, reward=float(agent == "oracle"))
        if agent == "oracle":  # its answer to one task never arrives, so the set still scores 5 of 6
            trial = folder.harbor / "ill-p2__x/result.json"
            trial.write_text(trial.read_text().replace('"reward": 1.0', '"reward": 0.0'))
            results(s, folder)
        return folder

    monkeypatch.setattr(scoring, "run", ran)
    assert scoring.check("toy/full") == 1
    assert "on 1 of 6 atom tasks: ill-p2" in capsys.readouterr().out


def test_check_allows_tasks_where_no_answer_is_right(toy, monkeypatch, capsys):
    s = building.build("toy/full")

    def ran(ref, agent, *_):
        folder = _run(s, agent, reward=float(agent == "oracle"))
        if agent == "nop":  # as when the authors read a missing answer as 0, and 0 is the truth
            trial = folder.harbor / "ill-p2__x/result.json"
            trial.write_text(trial.read_text().replace('"reward": 0.0', '"reward": 1.0'))
            results(s, folder)
        return folder

    monkeypatch.setattr(scoring, "run", ran)
    assert scoring.check("toy/full") == 0
    assert "no answer is right too (allowed) on 1 of 6 atom tasks: ill-p2" in capsys.readouterr().out


def test_an_open_dataset_is_downloaded_once_and_checked(toy, tmp_path):
    import hashlib

    f = tmp_path / "open.json"
    f.write_text("[[50, true]]")
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    more = f'licensed = false\n[[data.downloads]]\nurl = "{f.as_uri()}"\nsha256 = "{sha}"\nto = "patients.json"\n'
    (toy / "adapter.toml").write_text(CARD.replace('"2.0"', '"3.0"') + more)
    assert load(building.build("toy/full").card, Built).tasks == 2
    f.unlink()
    building.build("toy/full")  # kept from the first time
    (toy / "adapter.toml").write_text(CARD.replace('"2.0"', '"4.0"') + more.replace(sha, "0" * 64))
    f.write_text("[[50, true]]")
    with pytest.raises(protocol.ProtocolError, match="not the file"):
        building.build("toy/full")


def test_every_adapter_here_is_complete():
    assert protocol.adapters()
    for name, folder in protocol.adapters().items():
        card = load(folder.card, Adapter)
        assert card.name == name and folder.cases.is_file() and folder.score.is_file()
        names = [p.name for p in folder.templates.iterdir() if p.is_dir() and p.name != "common"]
        assert names
        for t in names:
            building.Template(folder, t)  # every blank that names a file finds it
