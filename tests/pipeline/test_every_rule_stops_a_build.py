"""Each of the Core's eight rules stops a real build and shows in a real check.

The Core says what a rule is; the Pipeline runs it. A rule that the Pipeline brings the wrong facts, or files under no
name, protects nobody. So each test here makes one mistake in a good recipe, the dummy benchmark "last potassium
value" on an invented hospital, and asks for exactly one rule to stop it, in `check` and in `build`.
"""
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "recipe_lab"))
import bad  # noqa: E402
import harness  # noqa: E402
import make_data  # noqa: E402

from medomni.core.protocol import BuiltTask, Card, Result, Score, Scorer  # noqa: E402
from medomni.core.promises import RULES  # noqa: E402
from medomni.pipeline.checks import parity, privacy  # noqa: E402
from medomni.pipeline import data as data_  # noqa: E402
from medomni.pipeline.construct import check, task_set  # noqa: E402
from medomni.pipeline.evaluate import score  # noqa: E402

RECIPE = "dummy-lookup"


@pytest.fixture(autouse=True)
def own_home(monkeypatch):
    monkeypatch.setenv("MEDOMNI_HOME", "")  # the harness names its own; this puts the old one back afterwards


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("invented")
    make_data.main(folder)
    return folder


def stopped(report):
    return sorted(rule for rule, problems in report.items() if problems)


def both(tmp_path, data, mistake=None, policy=True):
    """The rules that stop this recipe in a check, and the words of the build that refuses it."""
    report = harness.check(tmp_path / "check", RECIPE, data, mistake, policy)
    try:
        folder, copies = harness.place(tmp_path / "lab", RECIPE, data, mistake, policy)
        harness.home(tmp_path, folder.parents[1])
        (tmp_path / "cache").mkdir()
        task_set.build(folder, "main", copies, tmp_path / "cache", tmp_path / "set")
        refused = ""
    except task_set.Refused as e:
        refused = str(e)
    assert not refused or not (tmp_path / "set").exists()  # a refused build leaves nothing
    return stopped(report), refused


def swap(file, old, new):
    text = file.read_text()
    assert text.count(old) == 1
    file.write_text(text.replace(old, new))


def test_a_good_recipe_passes_every_rule(tmp_path, data):
    report = harness.check(tmp_path, RECIPE, data)
    assert report.passed and report.tasks == 20 and set(report) == {task_set.BUILDS, *RULES} and report.conditions == []


def test_no_data_in_the_recipe_stops_a_patients_id_and_a_picture(tmp_path, data):
    found, refused = both(tmp_path / "id", data, bad.patient_id)
    assert found == [privacy.NO_DATA] and privacy.NO_DATA in refused  # a build stops on it too, not only a check
    assert both(tmp_path / "png", data, lambda recipe, copy: (recipe / "figure.png").write_bytes(b"\x89PNG\0"))[0] == [privacy.NO_DATA]


def test_no_data_in_the_recipe_stops_a_builder_that_writes_into_it(tmp_path, data):
    def writes(recipe, copy):
        swap(recipe / "builder.py", "    def cases(self):\n", "    def cases(self):\n        (self.recipe / 'debug.txt').write_text('chosen')\n")
    found, refused = both(tmp_path, data, writes)
    assert found == [privacy.NO_DATA] and "the builder changed the recipe" in refused


def test_no_data_in_the_recipe_stops_tasks_that_need_no_data(tmp_path, data):
    def ready(recipe, copy):
        swap(recipe / "builder.py", "    def cases(self):\n",
             "    def build(self, out):\n        from medomni.core.protocol import BuiltTask\n"
             "        files = list((self.data / 'mimic-iv-hosp').rglob('*.gz'))\n        if files and files[0].stat().st_size:\n            yield from super().build(out)\n            return\n"
             "        for n in range(20):\n            (out / 'tasks' / f't{n}').mkdir(parents=True)\n            yield BuiltTask(name=f't{n}')\n\n    def cases(self):\n")
    assert privacy.NO_DATA in both(tmp_path, data, ready)[0]


def test_only_named_data_stops_a_set_that_names_none(tmp_path, data):
    def unnamed(recipe, copy):
        card = (recipe / "benchmark.toml").read_text()
        (recipe / "benchmark.toml").write_text(card[:card.index("[[data]]")])
    found, refused = both(tmp_path, data, unnamed)
    assert found == [privacy.ONLY_NAMED] and privacy.ONLY_NAMED in refused


def test_a_builder_is_handed_only_the_data_its_card_names(tmp_path, data):
    folder, copies = harness.place(tmp_path, RECIPE, data)
    (copies / "another").mkdir()
    with task_set.handed(Card.model_validate(task_set.benchmarks.card(folder)), "main", copies) as given:
        assert sorted(p.name for p in given.iterdir()) == ["mimic-iv-hosp"] and given != copies


def test_public_needs_proof_stops_licensed_data_without_a_policy(tmp_path, data):
    found, refused = both(tmp_path, data, policy=False)
    assert found == [privacy.PUBLIC] and privacy.PUBLIC in refused


def test_only_a_copy_that_medomni_fetched_is_public(tmp_path):
    content = b"rank\n1\n2\n"
    need = Card(protocol=2, kind="native", name="toy", version="1.0", title="T", authors="A", license="MIT", measure="m", sets={"main": {"about": "a", "tasks": 1}},
                data=({"name": "cases", "version": "1", "get": "public", "downloads": ({"url": "https://example.org/cases.csv", "sha256": hashlib.sha256(content).hexdigest(), "to": "cases.csv"},)},)).data[0]
    by_hand, ours = tmp_path / "by-hand", tmp_path / "ours"
    by_hand.mkdir()
    (by_hand / "cases.csv").write_bytes(content)
    assert data_.fetched(need, by_hand) is False  # the right hash proves nothing: a card can list the hashes of licensed files
    data_.fetch(need, ours, get=lambda url, to: to.write_bytes(content))
    assert data_.fetched(need, ours) is True
    (ours / "more.csv").write_text("x")
    assert data_.fetched(need, ours) is False  # one file more, and no public address accounts for the copy
    with pytest.raises(ValueError, match="another hash"):
        data_.fetch(need, tmp_path / "wrong", get=lambda url, to: to.write_bytes(b"other"))
    with pytest.raises(ValueError, match="no public https address"):
        data_.fetch(need.model_copy(update={"downloads": (need.downloads[0].model_copy(update={"url": "file:///srv/mimic/patients.csv"}),)}), tmp_path / "local")


def test_the_licences_places_stops_a_cloud_judge(tmp_path, data):
    folder, copies = harness.place(tmp_path / "lab", RECIPE, data)
    harness.home(tmp_path, folder.parents[1])
    assert stopped(check.recipe(folder, "main", copies, judge="https://api.openai.com/v1")) == [privacy.PLACES]
    with pytest.raises(task_set.Refused, match=privacy.PLACES):
        task_set.build(folder, "main", copies, tmp_path / "cache", tmp_path / "set", judge="https://api.openai.com/v1")


def test_the_licences_places_stops_a_task_named_by_a_patient(tmp_path, data):
    def by_patient(recipe, copy):
        swap(recipe / "builder.py", 'f"p{n:03d}"', 'f"p{person}"')
    found, refused = both(tmp_path, data, by_patient)
    report = harness.check(tmp_path / "again", RECIPE, data, by_patient)
    assert found == [privacy.PLACES] and "9000" not in refused + " ".join(report[privacy.PLACES])  # the id is never repeated


def test_the_licences_places_stops_a_score_that_names_a_patient_or_a_task(tmp_path):
    class PerTask(Scorer):
        def score(self, results):
            return Score(value=1.0, parts={f"{r.task.name}_right": 1.0 for r in results})

    class PerPatient(Scorer):
        def score(self, results):
            return Score(value=1.0, parts={"subject_90000006": 1.0})

    class Plain(Scorer):
        def score(self, results):
            return Score(value=1.0, parts={"auroc": 0.5})

    results, ids = [Result(task=BuiltTask(name="stay-001"), finished=True, folder=tmp_path)], (r"(?<!\d)(?:[19]\d{7})(?!\d)",)
    make = lambda kind: kind(tmp_path, "main", tmp_path, tmp_path)  # noqa: E731
    assert score.official(make(Plain), results, licensed=True, ids=ids).value == 1.0
    assert score.official(make(PerTask), results, licensed=False).value == 1.0  # with public data, a number for each task is fine
    for kind in (PerTask, PerPatient):
        with pytest.raises(score.Refused, match=privacy.PLACES):
            score.official(make(kind), results, licensed=True, ids=ids)


def test_closed_network_stops_an_open_task(tmp_path, data):
    found, refused = both(tmp_path, data, bad.open_network)
    assert found == [privacy.CLOSED] and "could reach the internet" in refused


def test_closed_network_stops_a_compose_file_that_closes_nothing(tmp_path, data):
    def compose(recipe, copy):
        (recipe / "templates/lookup/environment").mkdir(exist_ok=True)
        (recipe / "templates/lookup/environment/docker-compose.yaml").write_text("services:\n  main:\n    network_mode: host\n")
    assert both(tmp_path, data, compose)[0] == [privacy.CLOSED]


def test_the_right_data_stops_another_version(tmp_path, data):
    found, refused = both(tmp_path, data, bad.wrong_version)
    assert found == [parity.RIGHT_DATA] and "the recipe needs version 3.1" in refused


def test_a_release_that_states_no_version_counts_as_the_one_its_package_describes(tmp_path, data):
    folder, copies = harness.place(tmp_path / "lab", RECIPE, data)
    package = folder.parents[1] / "datasets" / harness.DATASET / "dataset.yaml"
    swap(package, 'verify:\n  version: {file: core/CHANGELOG.txt, contains: "MIMIC-IV v3.1", version: "3.1"}\n', "")
    harness.home(tmp_path, folder.parents[1])
    assert check.recipe(folder, "main", copies).passed  # the package describes 3.1, and the card needs 3.1
    swap(package, 'version: "3.1"', 'version: "3.0"')
    assert stopped(check.recipe(folder, "main", copies)) == [parity.RIGHT_DATA]  # the package describes another release


def test_all_tasks_stops_a_lost_case_and_a_folder_without_a_task(tmp_path, data):
    found, refused = both(tmp_path / "lost", data, bad.lost_case)
    assert found == [parity.ALL_TASKS] and "says 20 tasks, and 19 were built" in refused

    def stray(recipe, copy):
        swap(recipe / "builder.py", "    def cases(self):\n", "    def build(self, out):\n        (out / 'tasks' / 'old').mkdir(parents=True)\n        yield from super().build(out)\n\n    def cases(self):\n")
    found, refused = both(tmp_path / "stray", data, stray)
    assert found == [parity.ALL_TASKS] and "belong to no task" in refused


def test_the_same_tasks_stops_a_random_choice_without_a_seed(tmp_path, data):
    assert both(tmp_path, data, bad.no_seed)[0] == [parity.SAME_TASKS]


def test_the_same_tasks_stops_a_task_that_names_the_folder_of_the_data(tmp_path, data):
    def path(recipe, copy):
        swap(recipe / "builder.py", 'shown={"environment/data/labs.csv": labs', 'shown={"environment/data/labs.csv": f"# from {self.data}\\n" + labs')
    folder, copies = harness.place(tmp_path / "lab", RECIPE, data, path)
    harness.home(tmp_path, folder.parents[1])
    assert stopped(check.recipe(folder, "main", copies)) == [parity.SAME_TASKS]  # one lab is enough: each build is handed the data under another path


def policy_of(recipe):
    return recipe.parents[1] / "datasets" / harness.DATASET / "policy.yaml"


def test_no_data_in_the_recipe_stops_a_licence_that_names_no_id_form(tmp_path, data):
    def no_ids(recipe, copy):
        file = policy_of(recipe)
        file.write_text("".join(line for line in file.read_text().splitlines(keepends=True) if not line.startswith("ids:")))

    found, refused = both(tmp_path, data, no_ids)
    assert found == [privacy.NO_DATA] and privacy.NO_DATA in refused  # nobody can look for an id, so it is no pass


def test_a_licence_with_a_condition_passes_and_the_check_says_the_condition(tmp_path, data):
    def conditional(recipe, copy):
        swap(policy_of(recipe), "  cloud: deny", "  cloud: conditional")
        policy_of(recipe).write_text(policy_of(recipe).read_text() + 'route_conditions: {cloud: "only a service that keeps nothing"}\n')

    folder, copies = harness.place(tmp_path / "lab", RECIPE, data, conditional)
    harness.home(tmp_path, folder.parents[1])
    report = check.recipe(folder, "main", copies, judge="https://api.openai.com/v1")
    assert report.passed and len(report.conditions) == 1 and "keeps nothing" in report.conditions[0]


def test_two_labs_compare_their_builds_by_the_fingerprint_alone(tmp_path, data):
    harness.fingerprint(tmp_path / "a", RECIPE, data)
    harness.fingerprint(tmp_path / "b", RECIPE, data)
    assert check.same_as(tmp_path / "a/set", tmp_path / "b/set/fingerprint.json") == []

    def other_words(recipe, copy):  # one more line in every question: other tasks
        for file in (recipe / "templates").rglob("instruction.md"):
            file.write_text(file.read_text() + "\nAnswer with the number only.\n")

    harness.fingerprint(tmp_path / "c", RECIPE, data, other_words)
    assert check.same_as(tmp_path / "a/set", tmp_path / "c/set/fingerprint.json")
