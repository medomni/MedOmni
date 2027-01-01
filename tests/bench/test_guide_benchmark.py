"""The benchmark of the guide "Write a benchmark" works as it is printed: its files are read from the page. No Docker."""
import re
import shutil
from pathlib import Path

import pytest

from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load
from medomni.pipeline.evaluate import data, protocol
from medomni.pipeline.evaluate.protocol import build, recipes
from medomni.pipeline.evaluate.protocol.spec import Built

PAGE = Path("docs/guides/write-a-benchmark.md")


def write(to: Path) -> Path:
    """Every file of the page, where the page says it goes."""
    found = re.findall(r'^```\w+ title="([^"]+)"\n(.*?)^```$', PAGE.read_text(encoding="utf-8"), re.M | re.S)
    for name, text in found:
        file = to / name if name.startswith("my-data/") else to / "my-folder" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    assert len(found) == 12
    return to / "my-folder"


@pytest.fixture
def folder(tmp_path, monkeypatch):
    mine = write(tmp_path)
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    workspace.ensure()
    with open(workspace.config_path(), "a") as f:
        f.write(f"private: {mine}\n")
    assert data.connect("my-data", str(tmp_path / "my-data"), version="1.0") == 0
    return mine


def test_it_builds_and_passes_the_eight_rules(folder, capsys):
    s = build.build("my-benchmark/full")
    card = load(s.card, Built)
    assert card.tasks == 4 and card.licensed == ("my-data",)
    assert (s.tasks / "highest-case-1/tests/answer.txt").read_text() == "5.3"
    assert "P-0" not in "".join(f.read_text() for f in s.root.rglob("*") if f.is_file())
    import sys

    assert recipes.rules("my-benchmark/full", folder / "benchmarks/my-benchmark", workspace.load(), sys.stdout)


@pytest.mark.parametrize("file, old, new, says", [
    ("benchmarks/my-benchmark/builder.py", 'f"case-{n}"', "patient", "The licence's places"),
    ("benchmarks/my-benchmark/builder.py", "import csv\n", "import csv  # P-0001\n", "No data in the recipe"),
    ("benchmarks/my-benchmark/benchmark.toml", "tasks = 4", "tasks = 5", "All tasks"),
    ("benchmarks/my-benchmark/templates/highest/task.toml", '[environment]\nnetwork_mode = "no-network"\n', "[environment]\n", "Closed network"),
])
def test_each_mistake_of_the_table_is_named(folder, file, old, new, says):
    text = (folder / file).read_text()
    assert old in text
    (folder / file).write_text(text.replace(old, new))
    with pytest.raises(protocol.ProtocolError, match=says):
        build.build("my-benchmark/full")


def test_no_policy_is_named_too(folder):
    (folder / "datasets/my-data/policy.yaml").unlink()
    with pytest.raises(protocol.ProtocolError, match="needs proof"):
        build.build("my-benchmark/full")
    shutil.rmtree(folder)
