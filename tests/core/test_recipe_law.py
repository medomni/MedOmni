"""The law of a recipe:  recipe + licensed data = the complete tasks.

Three tests keep it. If someone weakens the mechanism, one of them fails under the recipe's own name. They use a real
recipe, the dummy benchmark "last potassium value", and an invented hospital in the form of MIMIC-IV.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline" / "recipe_lab"))
import harness  # noqa: E402
import make_data  # noqa: E402

from medomni.core.protocol import Recipe  # noqa: E402
from medomni.core import promises  # noqa: E402
from medomni.pipeline.checks import parity, privacy  # noqa: E402
from medomni.pipeline.construct import task_set  # noqa: E402

RECIPE = "dummy-lookup"


@pytest.fixture(autouse=True)
def own_home(monkeypatch):
    monkeypatch.setenv("MEDOMNI_HOME", "")  # the harness names its own; this puts the old one back afterwards


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("invented")
    make_data.main(folder)
    return folder


def test_same_recipe_and_data_give_the_same_tasks(tmp_path, data):
    one, two = harness.fingerprint(tmp_path / "lab-1", RECIPE, data), harness.fingerprint(tmp_path / "lab-2", RECIPE, data)
    assert one.tasks == 20 and one.sha256 == two.sha256 and one.recipe == two.recipe
    assert promises.differences(one, two) == [] and parity.same_tasks({"lab 1": one.sha256, "lab 2": two.sha256}) == []
    assert parity.same_tasks({"lab 1": one.sha256, "lab 2": "0" * 64, "lab 3": None}) == ["lab 2 gave other tasks", "lab 3 gave no tasks"]


def test_a_recipe_with_a_record_in_it_is_refused(tmp_path, data):
    folder, copies = harness.place(tmp_path, RECIPE, data)
    assert Recipe(folder=folder) and privacy.no_data(folder) == []
    (folder / "cohort.txt").write_text("the chosen patients: 90000006 90000007\n")
    harness.home(tmp_path, folder.parents[1])
    assert privacy.no_data(folder, task_set.ids_of(task_set.benchmarks.card(folder), "main")) == ["cohort.txt holds a patient's id"]


def test_without_the_data_a_recipe_gives_no_task(tmp_path, data):
    with pytest.raises(task_set.Refused, match="Ask PhysioNet"):
        harness.fingerprint(tmp_path, RECIPE, data, mistake=lambda recipe, copy: __import__("shutil").rmtree(copy))
    assert not (tmp_path / "set").exists()
