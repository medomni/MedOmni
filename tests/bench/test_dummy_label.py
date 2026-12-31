"""Everything made from a dummy copy says "dummy test", and nothing made from a real one does."""
import json
from types import SimpleNamespace

from medomni.pipeline import workspace
from medomni.pipeline.construct import common
from medomni.pipeline.construct.report.tables import Tables
from medomni.pipeline.contracts import RunRecord, load_lines
from medomni.pipeline.evaluate import runs
from medomni.pipeline.tasks import layout

SET = "medomni-bench/mimic-iv-dummy"


def _report(ws):
    return Tables().make(None, SimpleNamespace(set_name=None), SimpleNamespace(ws=ws))


def test_the_label_goes_from_the_data_to_the_report(tmp_path, monkeypatch, capsys):
    """A dummy MIMIC-IV with one command: no licence, no key, no setup."""
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    (job,) = runs.run(SET, "stand-in")
    out, ws = capsys.readouterr().out, workspace.load()
    task_set, _ = runs.load_set(SET)
    for line in ("mimic-iv: ", *(f"{e.task}: built" for e in task_set.tasks), f"{job.name}: started", f"{job.name}: done"):
        assert any(x.startswith(line) and "dummy test" in x for x in out.splitlines()), line
    assert len(layout.dummy_tasks(layout.tree(ws), [e.task for e in task_set.tasks])) == 9
    assert {r.data for r in load_lines(job / "runs.jsonl", RunRecord)} == {"dummy"}
    assert "Dummy test" in (job / "DUMMY_TEST.txt").read_text() and common.dummy_note(job)
    assert runs.score(SET) == 0
    table = capsys.readouterr().out.splitlines()
    assert all("dummy test" in x for x in table if x.startswith("mimic-iv_")) and table[-1].startswith("Dummy test.")
    rows = [json.loads(x) for x in open(ws.results, encoding="utf-8")]
    assert {r["data"] for r in rows} == {"dummy"}

    # the same score on real data, beside it: its own table, and no label
    real = {k: v for k, v in rows[0].items() if k != "data"} | {"run_id": "real/1", "value": 0.75}
    with open(ws.results, "a", encoding="utf-8") as f:
        f.write(json.dumps(real) + "\n")
    first, second = _report(ws).text.split("## Dummy test")
    assert "0.750" in first and "0.500" not in first and "0.750" not in second and "0.500" in second


def test_real_patients_are_never_called_dummy():
    content = lambda ids, **kw: {"atoms": [{"subject": s} for s in ids], **kw}  # noqa: E731
    assert not layout.is_dummy(content(["12", "34"]))
    assert not layout.is_dummy(content(["12", "9900000001"]))
    assert layout.is_dummy(content(["9900000001", "9900000002"]))  # built before content.json said so
    assert layout.is_dummy(content(["DUMMY-1"])) and layout.is_dummy(content(["12"], data="dummy"))
