"""The Core: the form of a recipe, the eight rules by name, and the fingerprint. One test for each fact.
"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

from medomni.core import promises
from medomni.core.promises import RULES
from medomni.core.protocol import BuiltTask, Card, Recipe, Result, Score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "release"))
import core_check  # noqa: E402

CLOSED = '[environment]\nnetwork_mode = "no-network"\n'
DATA = {"name": "d", "version": "1", "get": "ask"}
CARD = dict(protocol=2, kind="native", name="toy", version="1.0", title="Toy", authors="A", license="MIT", measure="accuracy", sets={"main": {"about": "all", "tasks": 3}})


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text if isinstance(text, bytes) else text.encode())
    return root


def task(root, toml=CLOSED):
    return write(root, {"task.toml": toml, "instruction.md": "Do it.", "environment/data.csv": "a,b", "tests/test.sh": "exit 0"})


def test_the_core_names_eight_rules_in_two_promises():
    assert len(promises.PRIVACY) == 5 and len(promises.PARITY) == 3 and len(set(RULES)) == 8


def test_a_card_says_how_many_tasks_each_set_has():
    assert Card(**CARD).sets["main"].tasks == 3
    for sets in ({"main": "all"}, {"main": {"about": "all"}}, {"main": {"about": "all", "tasks": 0}}):
        with pytest.raises(ValueError):
            Card(**{**CARD, "sets": sets})


def test_a_card_has_no_unknown_line_and_no_exception_to_a_rule():
    for more in ({"licence": "MIT"}, {"allow": {"builder.py": "a person looked at it"}}):
        with pytest.raises(ValueError):
            Card(**CARD, **more)


def test_an_adapted_benchmark_gives_credit():
    with pytest.raises(ValueError):
        Card(**{**CARD, "kind": "adapted"})
    assert Card(**{**CARD, "kind": "adapted"}, paper="p", source="s")


def test_a_card_can_not_call_its_own_data_open():
    with pytest.raises(ValueError):
        Card(**CARD, data=({**DATA, "licensed": False},))


def test_a_score_is_a_finite_number_or_a_reason():
    assert Score(value=1.0) and Score(value=None, no_value="nobody died")
    for bad in (dict(value=None), dict(value=0.0, no_value="x"), dict(value=float("nan")), dict(value=1.0, parts={"a": float("inf")})):
        with pytest.raises(ValueError):
            Score(**bad)


def test_a_card_names_each_dataset_once_and_only_for_sets_it_has():
    assert Card(**CARD, data=({**DATA, "sets": ("main",)},))
    for data in ((DATA, DATA), ({**DATA, "sets": ("mian",)},)):
        with pytest.raises(ValueError):
            Card(**CARD, data=data)


def test_a_card_keeps_to_its_form():
    for change in ({"protocol": 1}, {"better": "bigger"}, {"name": "Toy Bench"}, {"version": "one"}, {"title": ""}):
        with pytest.raises(ValueError):
            Card(**{**CARD, **change})
    with pytest.raises(ValueError):
        Card(**CARD).name = "other"  # a card is read, never changed


@pytest.mark.parametrize("to", ["../x", "/etc/x", "a/../../x", ""])
def test_a_download_stays_inside_its_dataset(to):
    with pytest.raises(ValueError):
        Card(**CARD, data=({**DATA, "downloads": ({"url": "u", "sha256": "0" * 64, "to": to},)},))


def test_a_built_task_has_a_safe_name():
    assert BuiltTask(name="p001")
    for bad in ("../x", "a b", ""):
        with pytest.raises(ValueError):
            BuiltTask(name=bad)


def test_an_unfinished_task_counts_nothing(tmp_path):
    done = Result(task=BuiltTask(name="a"), finished=True, rewards={"reward": 1.0}, folder=tmp_path)
    assert done.reward == 1.0 and done.model_copy(update={"finished": False}).reward == 0.0
    assert Result(task=BuiltTask(name="a"), finished=True, folder=tmp_path).reward == 0.0


def test_a_folder_without_its_three_files_is_no_recipe(tmp_path):
    with pytest.raises(ValueError, match="is no recipe: it has no benchmark.toml and no builder.py and no score.py"):
        Recipe(folder=tmp_path)


def test_the_hash_of_tasks_covers_every_byte_path_and_folder(tmp_path):
    a, b = task(tmp_path / "a"), task(tmp_path / "b")
    same = promises.of([a])
    assert promises.of([b]) == same
    (b / "instruction.md").write_text("Do xx.")  # the same size
    assert promises.of([b]) != same
    (b / "instruction.md").write_text("Do it.")
    (b / "instruction.md").rename(b / "instruction.txt")
    assert promises.of([b]) != same
    assert promises.of([a, a]) != promises.of([a]) and promises.of([tmp_path / "a"]) == same


def test_a_link_in_a_task_set_is_refused(tmp_path):
    a = task(tmp_path / "a")
    (a / "link").symlink_to(a / "task.toml")
    with pytest.raises(ValueError, match="^link is a link"):
        promises.of([a])


def test_the_hash_of_tasks_covers_what_each_task_carries_for_the_score(tmp_path):
    a = write(tmp_path / "a", {"t/instruction.md": "Do it."})
    one = lambda **more: [BuiltTask(name="t", **more)]  # noqa: E731
    same = promises.of([a], one(about={"died": True}))
    assert promises.of([a], one(about={"died": True})) == same and promises.of([a]) != same
    assert promises.of([a], one(about={"died": False})) != same and promises.of([a], one(about={"died": True}, arm="x")) != same
    assert promises.of([a], one(about={"died": True}, until=datetime(2150, 3, 4))) != same


def test_the_hash_of_a_recipe_covers_every_file_of_it(tmp_path):
    write(tmp_path, {"builder.py": "x = 1", "question.md": "What is it?", "__pycache__/builder.pyc": "0"})
    same = promises.recipe_hash(tmp_path, "any/1", {"d": "1"})
    assert same.startswith("rcp1:") and same == promises.recipe_hash(tmp_path, "any/1", {"d": "1"})
    assert promises.recipe_hash(tmp_path, "any/2", {"d": "1"}) != same and promises.recipe_hash(tmp_path, "any/1", {"d": "2"}) != same
    (tmp_path / "__pycache__/builder.pyc").write_text("1")
    assert promises.recipe_hash(tmp_path, "any/1", {"d": "1"}) == same  # Python's own files don't count
    (tmp_path / "question.md").write_text("What was it?")
    assert promises.recipe_hash(tmp_path, "any/1", {"d": "1"}) != same  # no builder chooses which files count


def test_two_fingerprints_differ_for_a_reason():
    mine = promises.Fingerprint(benchmark="toy", set="main", version="1.0", data={"d": "1"}, medomni="0.4.0", tasks=1, builder="toy/1", recipe="rcp1:x", sha256="0" * 64)
    assert promises.differences(mine, mine.model_copy(update={"medomni": "0.4.1"})) == []
    assert promises.differences(mine, mine.model_copy(update={"version": "1.1"}))
    assert promises.differences(mine, mine.model_copy(update={"sha256": "1" * 64})) != []
    assert promises.differences(mine, mine.model_copy(update={"sha256": "1" * 64, "data": {"d": "2"}})) == ["data: {'d': '1'} and {'d': '2'}"]
    assert promises.differences(mine, mine.model_copy(update={"sha256": "1" * 64, "recipe": "rcp1:y"})) == ["recipe: rcp1:x and rcp1:y"]


def test_the_core_imports_nothing_but_python_and_pydantic():
    assert core_check.outside(ROOT / "src/medomni/core") == []


def test_a_change_to_the_core_comes_alone():
    assert core_check.mixed(["src/medomni/core/protocol.py", "tests/core/test_a.py", "benchmarks/x/builder.py"]) == ["benchmarks/x/builder.py"]
    assert core_check.mixed(["benchmarks/x/builder.py", "src/medomni/pipeline/x.py"]) == []


def test_the_core_stays_small():
    lines = sum(len(f.read_text().splitlines()) for f in (ROOT / "src/medomni/core").rglob("*.py"))
    assert lines < 600  # the Core says what a recipe is and what is promised. How to look is in pipeline/checks
