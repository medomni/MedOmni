"""A dataset's questions are in its package or in MedOmni-Bench's folder, and every tool finds both."""
import shutil

import pytest

from medomni.pipeline import plugins
from medomni.pipeline.construct import data, task
from medomni.pipeline.construct.build import where
from medomni.pipeline.construct.build.pool import load_pair
from medomni.pipeline.construct.review.release_check import package_problems
from medomni.pipeline.construct.review.verdicts import dataset_binding

ONE = "mimic-iv_stroke-infarct-ed"


def repository(repo, folder):
    """A clone with only what these tests read."""
    shutil.copy(repo / "pyproject.toml", folder)
    for part in ("datasets/mimic-iv", "datasets/families", where.QUESTIONS + "/mimic-iv"):
        shutil.copytree(repo / part, folder / part)
    return folder / "datasets/mimic-iv"


def test_a_package_with_its_own_questions_keeps_them(repo, tmp_path):
    package = repository(repo, tmp_path)
    ours = where.rules(package)
    assert ours == tmp_path / where.QUESTIONS / "mimic-iv"
    before = dataset_binding(package)
    shutil.copytree(ours, package, dirs_exist_ok=True)  # as every package was in 0.3
    assert where.rules(package) == package and where.template(package, ONE).is_relative_to(package)
    shutil.rmtree(ours)
    assert dataset_binding(package) == before  # a sign-off does not see where the files are


def test_a_task_that_someone_added_is_found_in_either_place(repo, tmp_path, monkeypatch):
    package = repository(repo, tmp_path)
    monkeypatch.chdir(tmp_path)
    assert task.new("mine", "mimic-iv") == 0
    assert (tmp_path / where.QUESTIONS / "mimic-iv/tasks/mimic-iv_mine/template.yaml").is_file()
    theirs = package / "tasks/mimic-iv_theirs"  # where 0.3 wrote it
    shutil.copytree(where.template(package, ONE), theirs)
    file = theirs / "template.yaml"
    file.write_text(file.read_text().replace(ONE, theirs.name))
    pair = load_pair("mimic-iv_theirs@n20")
    assert pair.folder == theirs and len(pair.config_files()) == 4
    assert {"mimic-iv_mine", "mimic-iv_theirs", ONE} <= {d.name for d in where.templates(package)}


def test_the_policy_still_covers_questions(repo, tmp_path):
    package = repository(repo, tmp_path)
    labels = f"{where.QUESTIONS}/mimic-iv/labels.yaml"
    assert package_problems(tmp_path, [labels]) == []
    policy = package / "policy.yaml"
    policy.write_text(policy.read_text().replace("recipes: allow", "recipes: deny"))
    assert any("labels.yaml" in p for p in package_problems(tmp_path, [labels]))
    assert any("can't place" in p for p in package_problems(tmp_path, [f"{where.QUESTIONS}/mimic-iv/subjects.csv"]))


@pytest.fixture
def installed(repo, tmp_path, monkeypatch):
    """MedOmni from a wheel: its content is in the package's own folder, and there is no clone."""
    home = tmp_path / "site" / plugins.PACKAGED
    home.mkdir(parents=True)
    package = repository(repo, home)
    (home / "pyproject.toml").unlink()
    here = tmp_path / "work"
    here.mkdir()
    monkeypatch.chdir(here)
    monkeypatch.setattr(plugins, "home", lambda: home)
    return package, here


def test_new_pieces_go_in_the_current_folder_without_a_clone(installed, capsys):
    package, here = installed
    assert data.new("my-data") == 0 and task.new("mine", "mimic-iv") == 0
    assert (here / "datasets/my-data/policy.yaml").is_file()
    assert (here / "datasets/mimic-iv/tasks/mimic-iv_mine/cohorts/n20.yaml").is_file()
    assert capsys.readouterr().out.count(plugins.NOT_READ_YET) == 2
    assert not where.template(package, "mimic-iv_mine").exists()  # nothing is written into the installed package
    assert data.new("mimic-iv") == 1  # two datasets of one name would clash


def test_a_plugin_adds_a_task_to_a_built_in_dataset(installed, monkeypatch, capsys):
    package, here = installed
    monkeypatch.setattr(plugins, "folders", lambda: [plugins.Folder("medomni-one", "one", "one:content", here)])
    (here / "datasets").mkdir()
    monkeypatch.chdir(here / "datasets")  # anywhere inside the content folder
    assert task.new("mine", "mimic-iv") == 0 and task.new("mine", "mimic-iv") == 1
    assert plugins.NOT_READ_YET not in capsys.readouterr().out
    folder = here / "datasets/mimic-iv/tasks/mimic-iv_mine"
    shutil.copytree(where.template(package, ONE), folder, dirs_exist_ok=True)
    file = folder / "template.yaml"
    file.write_text(file.read_text().replace(ONE, folder.name))
    pair = load_pair("mimic-iv_mine@n20")
    assert pair.folder == folder and "studio/datasets/mimic-iv/tasks/mimic-iv_mine/template.yaml" in pair.config_files()
    shutil.copy(package / "dataset.yaml", here / "datasets/mimic-iv")  # a whole dataset of that name is a clash, not an addition
    assert folder not in where.templates(package)
