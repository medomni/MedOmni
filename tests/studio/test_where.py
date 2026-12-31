"""A dataset's questions are in its package or in MedOmni-Bench's folder, and every tool finds both."""
import shutil

from medomni.pipeline.construct import task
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
