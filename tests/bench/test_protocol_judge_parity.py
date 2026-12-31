"""LLM as judge and the parity check, on the made-up benchmark. No judge is called."""
import pytest

from medomni.pipeline.evaluate import protocol
from medomni.pipeline.evaluate.protocol import build as building
from medomni.pipeline.evaluate.protocol import parity as comparing
from medomni.pipeline.evaluate.protocol import run as running
from medomni.pipeline.evaluate.protocol import score as scoring
from medomni.pipeline.contracts.base import load
from medomni.pipeline.evaluate.protocol.spec import Built, Compared, Judged, Parity, Run, Score, write_json

from .test_protocol import CARD, _run, toy  # noqa: F401

JUDGE = '[judge]\nmodel = "${JUDGE_MODEL:-authors/judge}"\nurl = "${JUDGE_URL:-https://api.example.com/v1}"\n'
TASK = """[environment]
network_mode = 'no-network'
[verifier]
environment_mode = 'separate'
[verifier.environment]
network_mode = 'allowlist'
allowed_hosts = ['{{judge_host}}']
[verifier.env]
KEY = '${JUDGE_KEY}'
"""
HERE = "192.0.2.7"  # stands for this machine's own address


@pytest.fixture
def judged(toy, monkeypatch):  # noqa: F811
    (toy / "adapter.toml").write_text(CARD.replace("[[data]]", JUDGE + "[[data]]"))
    (toy / "templates/common/task.toml").write_text(TASK)
    monkeypatch.setenv("JUDGE_KEY", "sesame")
    monkeypatch.setattr(running, "_harbor", lambda: ("harbor", "0"))
    monkeypatch.setattr(running, "_start", lambda *_: None)
    from medomni.pipeline.evaluate.protocol import judge
    real = judge._is_here
    monkeypatch.setattr(judge, "_is_here", lambda name: name == HERE or real(name))
    return toy


def test_the_tests_reach_the_judge_and_nothing_else(judged, monkeypatch):
    s = building.build("toy/full")
    assert "allowed_hosts = ['api.example.com']" in (s.tasks / "age-p1/task.toml").read_text()
    monkeypatch.setenv("JUDGE_URL", f"http://{HERE}:8000/v1")
    with pytest.raises(protocol.ProtocolError, match="another judge address; build it again"):
        running.run("toy/full", "oracle")
    assert HERE in (building.build("toy/full").tasks / "age-p1/task.toml").read_text()
    (judged / "templates/common/task.toml").write_text(TASK.replace("']", "', 'example.org']"))
    with pytest.raises(protocol.ProtocolError, match="could reach the network"):
        building.build("toy/full")


def test_licensed_data_goes_only_to_a_judge_it_may_go_to(judged, monkeypatch, capsys):
    building.build("toy/full")
    with pytest.raises(protocol.ProtocolError, match="because of the judge"):  # a cloud judge, and data with no policy
        running.run("toy/full", "oracle")
    monkeypatch.setenv("JUDGE_URL", f"http://{HERE}:8000/v1")
    monkeypatch.setenv("JUDGE_MODEL", "mine")
    s = building.build("toy/full")
    ran = running.run("toy/full", "oracle")
    assert load(ran.card, Run).judge == Judged(model="mine", authors_model="authors/judge", route="local")
    assert "LLM as judge: mine, local" in capsys.readouterr().out
    assert not any("sesame" in f.read_text() for root in (ran.root, s.root) for f in root.rglob("*") if f.is_file())
    monkeypatch.setenv("JUDGE_MODEL", "other")
    with pytest.raises(protocol.ProtocolError, match="used another judge"):
        running.resume(ran.root.name)


@pytest.mark.parametrize("change, says", [
    ({"JUDGE_URL": "http://127.0.0.1:8000/v1"}, "the container itself"), ({"JUDGE_URL": "http://api.example.com/v1"}, "https"),
    ({"JUDGE_KEY": None}, "export JUDGE_KEY")])
def test_a_judge_that_would_fail_stops_the_run_first(judged, monkeypatch, change, says):
    for name, value in change.items():
        monkeypatch.setenv(name, value) if value else monkeypatch.delenv(name)
    building.build("toy/full")
    with pytest.raises(protocol.ProtocolError, match=says):
        running.run("toy/full", "oracle")


def test_the_score_names_its_judge(judged):
    s = building.build("toy/full")
    run = _run(s)
    by = Judged(model="mine", authors_model="authors/judge", route="local")
    write_json(run.card, load(run.card, Run).model_copy(update={"judge": by}))
    scoring.score("toy/full")
    assert load(run.score, Score).judge == by


def test_only_the_sets_that_use_a_judge_have_one(judged):
    (judged / "adapter.toml").write_text(CARD.replace("[[data]]", JUDGE + 'sets = ["small"]\n[[data]]').replace("[sets]", '[sets]\nsmall = "a part"'))
    (judged / "templates/common/task.toml").write_text("[environment]\nnetwork_mode = 'no-network'\n")
    assert load(building.build("toy/full").card, Built).judge is None
    assert load(building.build("toy/small").card, Built).judge_host == "api.example.com"


def test_a_licensed_set_needs_tests_with_no_network(toy):  # noqa: F811
    (toy / "templates/common/task.toml").write_text("[environment]\nnetwork_mode = 'no-network'\n[verifier.environment]\ncpus = 1\n")
    with pytest.raises(protocol.ProtocolError, match="could reach the network"):
        building.build("toy/full")


PARITY = """
from pathlib import Path
from medomni.pipeline.evaluate.protocol.parity_rules import Answer, ParityRules

class Toy(ParityRules):
    def authors_questions(self):
        return {{f"age-p{{n}}": f"About P{{n}}. How old?" for n in (1, 2, 3)}}
{more}
Toy.main()
"""
SCORED = """
    def authors_answers(self):
        return [Answer(t, self.work, 1.0, "r1") for t in self.tasks]
    def authors_benchmark_scores(self):
        return {{"r1": {score}}}
    def images(self, tasks):
        return {{}}
    def our_score(self, answer):
        return {ours}
"""


def _parity(toy, more="", question=None):  # noqa: F811
    text = PARITY.format(more=more)
    (toy / "parity.py").write_text(text.replace("How old?", question) if question else text)
    return comparing.parity("toy/full")


def test_every_benchmark_gets_the_rules(toy, capsys):  # noqa: F811
    s = building.build("toy/full")
    assert comparing.parity("toy/full") == 1  # nothing of the authors' to compare with is no pass
    assert "nothing could be compared" in capsys.readouterr().out
    p = load(s.parity, Parity)
    assert {p.questions.result, p.answer_key.result, p.task_scores.result, p.benchmark_score.result} == {"not possible"}


def test_a_descendant_gives_the_authors_side(toy):  # noqa: F811
    s = building.build("toy/full")
    assert _parity(toy) == 0
    p = load(s.parity, Parity)
    assert (p.questions.result, p.questions.compared, p.task_scores.result) == ("same", 3, "not possible")
    assert _parity(toy, question="What age?") == 1
    assert _parity(toy, "    def explain(self, *a): return 'reworded'\n", question="What age?") == 0
    assert load(s.parity, Parity).questions.explained == {"reworded": 3}


def test_published_answers_are_scored_by_us(toy):  # noqa: F811
    s = building.build("toy/full")
    assert _parity(toy, SCORED.format(ours=1.0, score=1.0)) == 0
    p = load(s.parity, Parity)
    assert (p.task_scores.same, p.benchmark_score.same) == (6, 1)
    assert _parity(toy, SCORED.format(ours=1.0, score=0.5)) == 1  # the same task scores, another benchmark score
    assert _parity(toy, SCORED.format(ours=None, score=1.0)) == 1  # ours gave no score


def test_only_questions_may_differ_for_a_reason():
    ok = {"compared": 3, "same": 3}
    with pytest.raises(ValueError, match="must match"):
        Compared(questions=ok, answer_key=ok, benchmark_score=ok, task_scores={"compared": 3, "same": 2, "explained": {"close enough": 1}})
