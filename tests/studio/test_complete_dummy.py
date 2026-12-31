"""A complete dummy copy builds every task of its dataset."""
import pytest

from medomni.pipeline import workspace
from medomni.pipeline.construct.build import checks, where
from medomni.pipeline.construct.build.pool import draw, load_pair, pool, read_events, source_ids
from medomni.pipeline.construct.dummy import connect_dummy, find_package, make
from medomni.pipeline.families.dummy.datasets import MARKER, is_complete, is_dummy
from medomni.pipeline.loading import load

DATASETS = ("aireadi", "bdsp", "mimic-iv", "vitaldb")


@pytest.mark.parametrize("dataset", DATASETS)
def test_every_n20_task_finds_its_patients(dataset, tmp_path):
    """Selection and answers of every template at n20; the whole build is `medomni-bench/smoke-dummy`."""
    package = find_package(dataset)
    d = make(package, tmp_path / "copy", subjects=60, complete=True)
    assert is_dummy(d.root) and is_complete(d.root) and (d.root / MARKER).is_file()
    load(package, d.root, tmp_path / "events")
    events = read_events(next((tmp_path / "events").rglob("events.parquet")))
    templates = [d.name for d in where.templates(package)]
    assert templates
    for t in templates:
        pair = load_pair(f"{t}@n20")
        r = pool(pair, events, source_ids(pair, events))
        drawn = draw(r)
        problems, too_few = checks.enough_patients(r, drawn)
        assert len(drawn) == 20 and not problems and not too_few, t


def test_a_smaller_dummy_copy_is_replaced_and_your_own_never(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    package = find_package("vitaldb")
    connect_dummy([package], workspace.ensure())
    small = workspace.load().datasets["vitaldb"].path
    connect_dummy([package], workspace.load(), complete=True)
    whole = workspace.load().datasets["vitaldb"].path
    assert is_dummy(small) and not is_complete(small) and is_complete(whole)
    assert "dummy test" in capsys.readouterr().out
    from medomni.pipeline.evaluate.data import connect

    mine = tmp_path / "mine"
    mine.mkdir()
    assert connect("vitaldb", str(mine)) == 0 and "dummy test" not in capsys.readouterr().out
    connect_dummy([package], workspace.load(), complete=True)
    assert workspace.load().datasets["vitaldb"].path == str(mine)


def test_a_package_without_whole_patients_says_so(tmp_path):
    from medomni.pipeline.construct.testing import DATASETS as SHAPES
    from medomni.pipeline.families.dummy.datasets import DummyError

    with pytest.raises(DummyError, match="hooks/dummy.py"):
        make(SHAPES / "dummy-omop", tmp_path / "x", complete=True)
