"""Every benchmark in benchmarks/ is whole: a card that loads, a builder, a scorer and a README.

A benchmark that only a dummy test has passed must say so at the top of its README, so that nobody reads a number
from it as a result. A planned benchmark holds its place with a README alone, which says that nothing is there yet.
"""
from pathlib import Path

import pytest

from medomni.pipeline import benchmarks

PLACES = sorted(p for p in Path("benchmarks").iterdir() if p.is_dir())
PLANNED = [p for p in PLACES if [f.name for f in p.iterdir()] == ["README.md"]]
FOLDERS = [p for p in PLACES if p not in PLANNED]
PLANNED_LINE = "**Planned. This folder holds its place, and there is no benchmark in it yet.**"
DUMMY_ONLY = "**Tested on dummy data only. Not yet run on real data.**"


def test_there_are_benchmarks():
    assert FOLDERS, "benchmarks/ is empty"


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_card_builder_scorer_and_readme(folder):
    card = benchmarks.card(folder)
    assert card.name == folder.name, f"{folder}: the card calls it {card.name!r}"
    assert card.sets, f"{folder}: the card names no set"
    benchmarks.builder(folder)
    benchmarks.scorer(folder)
    readme = folder / "README.md"
    assert readme.is_file(), f"{folder}: no README.md"
    text = readme.read_text(encoding="utf-8")
    assert text.startswith("# "), f"{readme}: the first line is not a title"
    assert "## How it was tested" in text, f"{readme}: it does not say how it was tested"


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_a_dummy_only_benchmark_says_so_at_the_top(folder):
    """The notice, when there is one, is in the first lines and not buried."""
    lines = (folder / "README.md").read_text(encoding="utf-8").split("\n")
    if DUMMY_ONLY in "\n".join(lines):
        assert DUMMY_ONLY in "\n".join(lines[:4]), f"{folder}: the dummy-data notice is not at the top"


@pytest.mark.parametrize("folder", PLACES, ids=lambda p: p.name)
def test_only_a_planned_benchmark_says_it_is_planned(folder):
    lines = (folder / "README.md").read_text(encoding="utf-8").split("\n")
    assert (PLANNED_LINE in lines[:4]) == (folder in PLANNED), folder
