"""The checks of the eight rules (pipeline/checks). One test for each fact that a check decides.
"""
import json
import re

import pytest

from medomni.core.promises import RULES
from medomni.core.protocol import BuiltTask, Card
from medomni.pipeline.checks import parity, policy, privacy

POLICY = dict(dataset="toy", version="1", access="credentialed", license=dict(id="x", url="y"), use=dict(commercial=False), sources=("z",),
              publish=dict.fromkeys(("schema", "templates", "recipes", "id_lists", "labels", "per_record_derived", "samples"), "deny"))
CLOSED = '[environment]\nnetwork_mode = "no-network"\n'
DATA = {"name": "d", "version": "1", "get": "ask"}
CARD = dict(protocol=2, kind="native", name="toy", version="1.0", title="Toy", authors="A", license="MIT", measure="accuracy", sets={"main": {"about": "all", "tasks": 3}})
IDS = (r"(?<!\d)(?:[19]\d{7})(?!\d)",)
INNER = {"networks": {"n": {"internal": True}}, "services": {"main": {"networks": ["n"]}}}


def rules(cloud="deny", **more):
    return policy.DataPolicy.model_validate_json(json.dumps({**POLICY, "routes": {"local": "allow", "cloud": cloud}, **more}))


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text if isinstance(text, bytes) else text.encode())
    return root


def task(root, toml=CLOSED):
    return write(root, {"task.toml": toml, "instruction.md": "Do it.", "environment/data.csv": "a,b", "tests/test.sh": "exit 0"})


def named(*names, arm=None, **about):
    return [BuiltTask(name=n, arm=arm, about=about) for n in names]


def test_the_checks_cover_the_eight_rules_of_the_core():
    assert (*privacy.RULES, *parity.RULES) == RULES


def test_a_recipe_of_text_is_clean(tmp_path):
    write(tmp_path, {"builder.py": "SEED = 20261228\n", "codes/lab_items.csv": "itemid,name\n50971,Potassium\n", "question.md": "问题" * 60, "config.yaml": "percentiles: " + ", ".join(map(str, range(40)))})
    assert privacy.no_data(tmp_path, IDS) == []


def test_a_link_a_compiled_file_and_a_binary_file_are_refused(tmp_path):
    write(tmp_path, {"builder.py": "x = 1", "cache.PYC": "x = 1", "figure.png": b"\x89PNG\r\n\x1a\n\0\0", "latin.txt": "caf\xe9".encode("latin-1")})
    (tmp_path / "link.txt").symlink_to(tmp_path / "builder.py")
    (tmp_path / "folder").symlink_to(tmp_path)
    assert privacy.no_data(tmp_path) == ["cache.PYC is not text; a recipe holds only what a person can read", "figure.png is not text; a recipe holds only what a person can read",
                                         "folder is a link", "latin.txt is not text; a recipe holds only what a person can read", "link.txt is a link"]


def test_a_patients_id_in_a_file_or_in_its_name_is_refused(tmp_path):
    write(tmp_path, {"cohort.txt": "chosen: 90000006, 90000007", "notes/p90000008.md": "odd values", "builder.py": "SEED = 97531246"})
    assert privacy.no_data(tmp_path, IDS) == ["builder.py holds a patient's id", "cohort.txt holds a patient's id", "notes/p90000008.md holds a patient's id"]
    assert "90000006" not in " ".join(privacy.no_data(tmp_path, IDS))  # a message never repeats what it found


def test_what_looks_like_an_id_and_is_not_in_the_data_is_none(tmp_path):
    write(tmp_path, {"cohort.txt": "chosen: 90000006", "builder.py": "SEED = 97531246"})
    assert privacy.id_like(tmp_path, IDS) == {"90000006", "97531246"}
    assert privacy.no_data(tmp_path, IDS, in_data={"90000006"}) == ["cohort.txt holds a patient's id"]
    assert privacy.no_data(tmp_path, IDS, in_data=set()) == []
    assert len(privacy.no_data(tmp_path, IDS, in_data=None)) == 2  # nobody looked in the data, so both count


def test_a_policy_says_where_its_patients_are_written_down(tmp_path):
    """`id_files`: data that can't be read as text is searched where it lists its patients, and nowhere else."""
    from medomni.pipeline import data

    copy = write(tmp_path / "copy", {"participants.tsv": "person_id\n1029\n1042\n", "scan.dcm": b"\0\0DICM 1200", "notes/free.txt": "visit 1200"})
    assert policy.id_files(rules(id_files=("participants.tsv",))) == ("participants.tsv",)
    assert policy.id_files(rules()) == () and policy.id_files(None) == ()
    assert data.occurs(["1029", "1200", "9999"], [copy]) is None  # the whole copy can't be read: nobody knows
    assert data.occurs(["1029", "1200", "9999"], [copy], ("participants.tsv",)) == {"1029"}  # 1200 is in the copy, and is no patient
    assert data.occurs(["1029"], [copy], ("no-such-file.tsv",)) is None  # a pattern that names nothing says nothing
    assert data.occurs(["1029"], [copy], ("../copy/participants.tsv",)) is None  # a pattern never leaves the copy


def test_a_task_set_names_its_data():
    card = Card(**{**CARD, "sets": {"main": {"about": "all", "tasks": 3}, "extra": {"about": "more", "tasks": 1}}}, data=({**DATA, "sets": ("extra",)},))
    assert [d.name for d in privacy.named(card, "extra")] == ["d"] and privacy.only_named(card, "extra") == []
    assert privacy.named(card, "main") == [] and len(privacy.only_named(card, "main")) == 1
    assert privacy.only_named(Card(**CARD, data=(DATA,)), "main") == [] and len(privacy.only_named(Card(**CARD), "main")) == 1


def test_only_a_fact_makes_data_public():
    assert [privacy.licensed(rules()), privacy.licensed(rules(), fetched=True), privacy.licensed(rules(access="open"))] == [True, True, False]
    assert privacy.licensed(None) is True  # no policy, and a copy that somebody brought: licensed
    assert privacy.licensed(None, fetched=True) is False  # MedOmni fetched every file from a public address itself


def test_licensed_data_without_a_policy_builds_nothing():
    assert len(privacy.public("d", None)) == 1 and privacy.public("d", None, fetched=True) == [] and privacy.public("d", rules()) == []


@pytest.mark.parametrize("address, where", [
    (None, "cloud"), ("", "cloud"), ("https://api.openai.com/v1", "cloud"), ("8.8.8.8", "cloud"), ("0.0.0.0", "cloud"), ("localhost.example.org", "cloud"),
    ("http://169.254.169.254/latest", "cloud"), ("http://[fe80::1]", "cloud"),
    ("http://localhost:8000/v1", "local"), ("127.0.0.1:8000", "local"), ("http://10.0.0.7:8000", "local"), ("http://host.docker.internal:8000/v1", "local"), ("http://[::1]:8000", "local")])
def test_a_model_is_placed_by_its_address(address, where):
    assert privacy.place(address) == where


def test_a_cloud_model_needs_a_policy_that_allows_it():
    openai, own = "https://api.openai.com/v1", "http://127.0.0.1:8000/v1"
    assert [privacy.may_read(p, openai) for p in (None, rules("deny"), rules("conditional"), rules("allow"))] == ["deny", "deny", "conditional", "allow"]
    assert [privacy.may_read(p, own) for p in (None, rules("deny"))] == ["allow", "allow"]
    assert privacy.readers("d", rules("deny"), [openai, own]) == ["d may not be read by a model at a cloud address"]
    assert privacy.readers("d", rules("conditional"), [openai]) == [] and privacy.readers("d", None, [openai]) != []


def test_a_condition_of_the_licence_is_said_in_its_own_words():
    openai = "https://api.openai.com/v1"
    assert privacy.conditions("d", rules("conditional", route_conditions={"cloud": "zero retention"}), [openai, openai]) == [
        "d: a model at a cloud address may read it only under this condition: zero retention"]
    assert privacy.conditions("d", rules("allow"), [openai]) == [] and privacy.conditions("d", rules("deny"), [openai]) == []


def test_no_name_that_leaves_the_machine_is_a_patients_id():
    assert privacy.no_ids(["stay-001", "p90000006", "p90000007"], IDS, "tasks") == ["names that look like a patient's id: 2 tasks"]
    assert privacy.no_ids(["stay-001", "case-590000061"], IDS, "tasks") == [] and privacy.no_ids(["p90000006"], (), "tasks") == []


def test_a_licensed_dataset_says_what_a_patients_id_looks_like():
    assert len(privacy.ids_named("d", rules())) == 1 and privacy.ids_named("d", rules(ids=(r"[19]\d{7}",))) == [] and privacy.ids_named("d", None) == []


def test_no_part_of_a_score_is_named_by_a_task():
    assert privacy.no_task_parts(["auroc", "stay-001_died", "stay-002_died"], ["stay-001", "stay-002"]) == ["2 parts of the score are named by a task; a score holds numbers over many tasks"]
    assert privacy.no_task_parts(["auroc", "brier"], ["stay-001", "a"]) == []


def test_the_core_sets_the_borders_of_an_id_itself():
    (pattern,) = policy.ids(rules(ids=(r"\b[19]\d{7}\b",)))
    assert re.search(pattern, "subject_90001234") and re.search(pattern, "p90001234x") and not re.search(pattern, "590001234") and policy.ids(None) == ()


@pytest.mark.parametrize("toml, wrong", [
    (CLOSED, 0), ("", 2), ("[environment]\n", 2), ('[environment]\nnetwork_mode = "none"\n', 2), (CLOSED + '[agent]\nnetwork_mode = "public"\n', 1),
    (CLOSED + '[verifier.environment]\ncpus = 1\n', 1),
    (CLOSED + '[verifier]\nnetwork_mode = "allowlist"\nallowed_hosts = ["judge.example.org:443"]\n', 0),
    (CLOSED + '[verifier]\nnetwork_mode = "allowlist"\nallowed_hosts = ["other.example.org"]\n', 1)])
def test_licensed_data_reaches_only_the_allowed_models(tmp_path, toml, wrong):
    t = task(tmp_path, toml)
    assert len(privacy.closed(t, True, ["judge.example.org"])) == wrong
    assert privacy.closed(t, False) == []


def test_a_task_toml_that_can_not_be_read_closes_nothing(tmp_path):
    for n, toml in enumerate(("[environment", b"\xff\xfe", "environment = 3\n")):
        t = task(tmp_path / str(n), "")
        (t / "task.toml").write_bytes(toml if isinstance(toml, bytes) else toml.encode())
        assert privacy.closed(t, True) == ["its task.toml can't be read, so nobody knows what the task can reach"]
    (t / "task.toml").unlink()
    assert len(privacy.closed(t, True)) == 1 and privacy.closed(t, False) == []


def test_a_compose_file_closes_the_network_itself_or_the_task_stops(tmp_path):
    open_, closed = task(tmp_path / "a", ""), task(tmp_path / "b", CLOSED)
    assert privacy.closed(open_, True, compose=INNER) == []  # Docker closes it, so task.toml doesn't matter
    for bad in ({}, {**INNER, "networks": {"n": {}}}, {**INNER, "services": {"main": {}}}):
        assert len(privacy.closed(open_, True, compose=bad)) == 1
        assert len(privacy.closed(closed, True, compose=bad)) == 1  # whatever task.toml says: Docker follows the compose file
        assert privacy.closed(closed, False, compose=bad) == []


@pytest.mark.parametrize("compose", [
    {"networks": {"n": {"internal": True}, "m": {"internal": True}}, "services": {"main": {"networks": ["n"]}}},  # two networks
    {"networks": {"n": {"internal": True}}, "services": {"main": {"networks": ["other"]}}},
    {"networks": {"n": {"internal": True}}, "services": {"main": {"networks": ["n", "other"]}}},
    {"networks": {"n": {"internal": True}}, "services": {"main": "image"}}, {"networks": ["n"], "services": {}}])
def test_only_one_internal_network_with_every_container_on_it_closes_a_task(compose):
    assert privacy.sealed(compose) is False


def test_a_task_may_mount_its_own_data_from_the_host():  # as the tasks of MedOmni-Bench do, since 0.3
    main = {"networks": ["inner"], "volumes": ["workspace:/workspace:rw", "../data:/task_data:ro"]}
    assert privacy.sealed({"networks": {"inner": {"internal": True}}, "volumes": {"workspace": {}}, "services": {"main": main}}) is True


def test_the_copy_is_the_version_that_the_card_names():
    assert parity.right_data("d", "3.1", "3.1") == []
    assert parity.right_data("d", "3.1", "2.2", "Ask PhysioNet.") == ["d: the recipe needs version 3.1, and your copy is version 2.2. Ask PhysioNet."]
    assert "not there" in parity.right_data("d", "3.1", "")[0]
    assert "nobody can tell" in parity.right_data("d", "3.1", None)[0]  # no package names a version: it stops


def test_the_count_is_the_cards_count():
    assert parity.all_tasks(3, named("a", "b", "c"), ["a", "b", "c"]) == []
    assert parity.all_tasks(3, named("a", "b"), ["a", "b"]) == ["benchmark.toml says 3 tasks, and 2 were built"]
    assert parity.all_tasks(3, [], []) == ["the builder made no tasks"]


def test_no_task_is_twice_and_every_folder_has_its_task():
    assert parity.all_tasks(3, named("a", "b", "b"), ["a", "b"]) == ["1 tasks are named twice, such as b"]
    assert parity.all_tasks(2, named("a", "b"), ["a"]) == ["1 tasks were named and have no folder, such as b"]
    assert parity.all_tasks(2, named("a", "b"), ["a", "b", "old"]) == ["1 entries under tasks/ belong to no task that the builder named, such as old"]


def test_every_arm_holds_the_same_cases():
    two = named("a", "b", arm="x", died=True) + named("a", "b", arm="y", died=True)
    assert parity.all_tasks(2, two, ["x/a", "x/b", "y/a", "y/b"]) == []
    assert parity.all_tasks(2, two[:3], ["x/a", "x/b", "y/a"]) == ["benchmark.toml says 2 tasks, and 1 were built under y"]
    other = named("a", "b", arm="x", died=True) + named("a", arm="y", died=True) + named("b", arm="y", died=False)
    assert parity.all_tasks(2, other, ["x/a", "x/b", "y/a", "y/b"]) == ["1 tasks are another case under another arm, such as b"]


def test_three_builds_give_one_hash():
    assert parity.same_tasks({"the first build": "a", "a build in another lab": "a", "a second build with the same cache": "a"}) == []
    assert parity.same_tasks({"the first build": "a", "a build in another lab": "b", "a second build with the same cache": None}) == [
        "a build in another lab gave other tasks", "a second build with the same cache gave no tasks"]
