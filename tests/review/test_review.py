"""The review searches (pipeline/review): what each one finds, and what it lets through.

They were rules of Core 2. Now they are a tool an author may run, and nothing depends on them.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from medomni.core.protocol import BuiltTask, Card, Recipe, Result, Score, TaskBuilder
from medomni.pipeline.review import answers, fair_score
from medomni.pipeline.review import recipe as clean
from medomni.pipeline.review import task as task_safety

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "release"))
import core_check  # noqa: E402

RULES = dict(dataset="toy", version="1", access="credentialed", license=dict(id="x", url="y"), use=dict(commercial=False), sources=("z",),
             publish=dict.fromkeys(("schema", "templates", "recipes", "id_lists", "labels", "per_record_derived", "samples"), "deny"))
CLOSED = '[environment]\nnetwork_mode = "no-network"\n'
CARD = dict(protocol=2, kind="native", name="toy", version="1.0", title="Toy", authors="A", license="MIT", measure="accuracy", sets={"main": {"about": "all", "tasks": 3}})


def task(root, toml=CLOSED, **files):
    for name, text in {"task.toml": toml, "instruction.md": "Do it.", "environment/data.csv": "a,b", "tests/answer.txt": "7", "tests/test.sh": "exit 0", "solution/solve.sh": "echo 7", **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


# ---- the protocol ----


def problems(*args, **kwargs):
    """Every problem of a task, whatever rule it breaks."""
    kwargs.pop("licensed", None)
    return [p for found in task_safety.problems(*args, **kwargs).values() for p in found]


# ---- the recipe is clean ----


def test_clean_finds_a_data_file_and_a_patients_id(tmp_path):
    write(tmp_path, {"builder.py": "x = 12345678", "a/labels.csv": "1", "notes.md": "fine"})
    found = clean.problems(tmp_path, ids=[r"\b1\d{7}\b"])
    assert found == ["a/labels.csv is a data file", "builder.py holds something that looks like a patient's id"] and "12345678" not in str(found)
    assert clean.problems(tmp_path, ids=[r"\b1\d{7}\b"], allowed={"a/labels.csv": "made up", "builder.py": "a constant"}) == []


def test_clean_finds_a_table_of_values_in_any_file(tmp_path):
    write(tmp_path, {"rules/expected.yaml": "died: [" + ", ".join("01" * 15) + "]\n", "score.py": "WEIGHTS = [0.5, 0.25, 0.25]\nYEARS = (2008, 2010, 2012)\n"})
    assert clean.problems(tmp_path) == ["rules/expected.yaml holds a table of values"]


def test_clean_refuses_what_nobody_can_read(tmp_path):
    write(tmp_path, {"cohort.pyc": "12345678,F,71", "stays.feather": "x", "LABELS.CSV": "1"})
    (tmp_path / "stays.feather").write_bytes(b"\x1f\x8b\0\xff packed")
    (tmp_path / "utf16.txt").write_bytes("12345678".encode("utf-16"))
    (tmp_path / "link").symlink_to(tmp_path / "LABELS.CSV")
    found = clean.problems(tmp_path, ids=[r"\b1\d{7}\b"])
    assert [f.split(" ", 1)[0] for f in found] == ["LABELS.CSV", "cohort.pyc", "link", "stays.feather", "utf16.txt"]
    assert "data file" in found[0] and "compiled" in found[1] and "link" in found[2] and "not text" in found[3] and "not text" in found[4]
    assert clean.problems(tmp_path, allowed={n: "looked at it" for n in ("LABELS.CSV", "cohort.pyc", "link", "stays.feather", "utf16.txt")}) == []
    assert len(clean.problems(tmp_path, allowed={"LABELS.CSV": ""})) == 5  # allowed needs a reason


def test_clean_finds_packed_data_and_an_id_in_a_file_name(tmp_path):
    write(tmp_path, {"builder.py": 'LABELS = "' + "01" * 120 + '"\n', "source.py": 'URL = "https://example.org/' + "a" * 300 + '"\n', "p12345678.txt": "fine"})
    (tmp_path / "nul.txt").write_bytes(b"plain words\0more")
    assert clean.problems(tmp_path, allowed={"builder.py": "seen", "p12345678.txt": "seen"}) == ["nul.txt is not text, so it can't be checked; if a person has looked at it, allow it by name"]
    (tmp_path / "nul.txt").unlink()
    assert clean.problems(tmp_path, ids=[r"(?<!\d)1\d{7}(?!\d)"]) == ["builder.py holds a very long word or lines without a space, as packed data does", "p12345678.txt holds something that looks like a patient's id"]
    write(tmp_path / "wrapped", {"stays.b64": ("QUJD" * 19 + "\n") * 8, "code.py": ("x" * 70 + "\n") * 7, "words.md": ("many words in a line of text, as people write them, " * 2 + "\n") * 9})
    assert clean.problems(tmp_path / "wrapped") == ["stays.b64 holds a very long word or lines without a space, as packed data does"]


def test_what_looks_like_an_id_and_is_not_in_the_data_is_none(tmp_path):
    write(tmp_path, {"builder.py": "SEED = 90000019\nfirst = 90000032", "p90000044.txt": "x"})
    ids = [r"(?<!\d)9\d{7}(?!\d)"]
    assert clean.distinctive(tmp_path, ids=ids) == {"90000019", "90000032", "90000044"}
    assert len(clean.problems(tmp_path, ids)) == 2  # nobody has looked in the data
    assert clean.problems(tmp_path, ids, in_data=[]) == []
    assert clean.problems(tmp_path, ids, in_data=["90000032"]) == ["builder.py holds something that looks like a patient's id"]
    assert clean.problems(tmp_path, ids, in_data=["90000044"]) == ["p90000044.txt holds something that looks like a patient's id"]


def test_a_table_is_24_numbers_and_not_a_few(tmp_path):
    write(tmp_path, {"few.yaml": "items: [" + ", ".join(["50971"] * 23) + "]", "many.txt": " ".join(["1"] * 24)})
    assert clean.problems(tmp_path) == ["many.txt holds a table of values"]


def test_clean_finds_a_value_from_the_data(tmp_path):
    write(tmp_path, {"instruction.md": "For example: 2150-03-04 12:30:00 50971 4.4\nAnswer before 2150-01-01 00:00.", "builder.py": "N = 1234567"})
    assert clean.distinctive(tmp_path) == {"2150-03-04 12:30", "2150-01-01 00:00", "1234567"}
    assert clean.problems(tmp_path, in_data=["2150-03-04 12:30"]) == ["instruction.md holds a value that is also in the data"]
    assert clean.problems(tmp_path, in_data=[]) == []


# ---- the licence ----


# ---- a task is safe ----


def test_a_task_has_every_part(tmp_path):
    t = task(tmp_path)
    (t / "instruction.md").unlink()
    assert problems(t, licensed=True) == ["no instruction.md"]
    (task(tmp_path / "b") / "tests/test.sh").unlink()
    assert problems(tmp_path / "b", licensed=True) == ["no tests/test.sh"]


def tasks(root, n, question, files=lambda i, answer: {}, answers=("died", "lived")):
    """n tasks of one set. Task i has the answer answers[i % len(answers)], in tests/answer.txt."""
    return {f"t{i:02d}": task(root / f"t{i:02d}", **{"instruction.md": question(i, answers[i % len(answers)]), "tests/answer.txt": answers[i % len(answers)],
                                               "solution/solve.sh": f"echo {answers[i % len(answers)]}", **files(i, answers[i % len(answers)])}) for i in range(n)}


def leaks(found):
    return answers.leaks(found)[0]


def test_a_copy_of_an_answer_file_is_a_leak_under_any_name(tmp_path):
    import gzip

    plain = tasks(tmp_path / "a", 4, lambda i, a: "Will the patient die?", lambda i, a: {"environment/note.txt": f"  {a}\n\n"})
    assert leaks(plain)[:4] == [f"t{i:02d}: the agent can read tests/answer.txt" for i in range(4)]  # blanks don't count
    long_ = "echo the patient {} in hospital > /workspace/out.txt"
    more = tasks(tmp_path / "b", 4, lambda i, a: "Will the patient die?", lambda i, a: {"solution/solve.sh": long_.format(a), "environment/run.sh": "#!/bin/bash\n" + long_.format(a)})
    assert leaks(more)[:4] == [f"t{i:02d}: the agent can read solution/solve.sh" for i in range(4)]  # with a line in front
    packed = tasks(tmp_path / "c", 4, lambda i, a: "Will the patient die?", lambda i, a: {"solution/solve.sh": long_.format(a)})
    for folder in packed.values():
        (folder / "environment/key.gz").write_bytes(gzip.compress((folder / "solution/solve.sh").read_bytes()))
    assert leaks(packed)[:4] == [f"t{i:02d}: the agent can read solution/solve.sh" for i in range(4)]


def test_a_file_that_every_task_has_is_no_answer(tmp_path):
    same = tasks(tmp_path, 4, lambda i, a: "Will the patient die?", lambda i, a: {"tests/Dockerfile": "FROM python:3.12", "environment/Dockerfile": "FROM python:3.12"})
    assert leaks(same) == []


def test_an_answer_at_a_fixed_place_is_a_leak(tmp_path):
    told = tasks(tmp_path / "a", 6, lambda i, a: f"Answer died or lived.\nRecorded outcome: {a}")
    assert leaks(told) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]
    column = tasks(tmp_path / "b", 6, lambda i, a: "Answer died or lived.", lambda i, a: {"environment/stay.csv": f"stay,left\n{i},{'DIED' if a == 'died' else 'HOME'}"})
    assert leaks(column) == ["environment/stay.csv: the answer stands at a fixed place, in 3 tasks"]
    folder = tasks(tmp_path / "c", 6, lambda i, a: "Answer died or lived.", lambda i, a: {f"environment/{a}/labs.csv": "k,4.1"})
    assert leaks(folder) == ["the names of the files: the answer stands at a fixed place, in 6 tasks"]
    number = tasks(tmp_path / "d", 6, lambda i, a: f"The last value was {a}. What was it?", answers=("4.25", "3.9", "5.1"))
    assert leaks(number) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]
    in_json = tasks(tmp_path / "e", 6, lambda i, a: f"Recorded outcome: {a}", lambda i, a: {"tests/answer.txt": "", "tests/answer.json": json.dumps({"outcome": a})})
    assert leaks(in_json) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]


def test_an_answer_among_other_values_is_no_leak(tmp_path):
    values = ("4.25", "3.9", "5.1", "4.4")
    table = lambda i, a: {"environment/labs.csv": "".join(f"2150-03-0{d} 10:00,potassium,{values[(i + d) % 4]}\n" for d in range(1, 5))}  # noqa: E731
    lookup = tasks(tmp_path / "a", 8, lambda i, a: "What was the last potassium value?", table, answers=values)
    assert leaks(lookup) == []  # the task is to find it: the same place holds three other values
    choices = tasks(tmp_path / "b", 8, lambda i, a: "What was it? Choose from: 3.9, 4.25, 4.4, 5.1.", answers=values)
    assert leaks(choices) == []
    words = tasks(tmp_path / "c", 8, lambda i, a: "Will the patient die? Answer died or lived.")
    assert leaks(words) == []
    letters = tasks(tmp_path / "d", 8, lambda i, a: f"Is it A or B? Recorded: {a}", answers=("A", "B"))
    assert leaks(letters) == []  # an answer under three characters never counts


def test_a_shared_line_that_names_a_task_is_that_tasks_line(tmp_path):
    found = tasks(tmp_path, 6, lambda i, a: "Answer died or lived.")
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/outcomes.csv").write_text("".join(f"t{i:02d},{'died' if i % 2 == 0 else 'lived'}\n" for i in range(6)))
    assert answers.leaks(found, tmp_path / "shared")[0] == ["shared/outcomes.csv: the answer stands at a fixed place, in 6 tasks"]
    (tmp_path / "shared/outcomes.csv").write_text("How outcomes are written: died or lived\n")
    assert answers.leaks(found, tmp_path / "shared")[0] == []


def test_a_tell_tale_counts_only_when_it_can_not_be_chance(tmp_path):
    hint = lambda i, a: {"environment/stay.csv": f"stay,ward\n{i},{'palliative' if a == '1' else 'general'}"}  # noqa: E731
    said = "environment/stay.csv: something stands in exactly the tasks that share one answer"
    few = tasks(tmp_path / "a", 12, lambda i, a: "Give the risk of death.", hint, answers=("1", "0", "0"))
    assert answers.leaks(few) == ([], [said + ". With 12 tasks that can be chance (1 in 245,025), so a person looks"])
    many = tasks(tmp_path / "b", 60, lambda i, a: "Give the risk of death.", hint, answers=("1", "0", "0"))
    assert answers.leaks(many) == ([said], [])
    none = tasks(tmp_path / "c", 60, lambda i, a: "Give the risk of death.", lambda i, a: {"environment/stay.csv": f"stay,ward\n{i},general"}, answers=("1", "0", "0"))
    assert answers.leaks(none) == ([], [])
    two = tasks(tmp_path / "d", 8, lambda i, a: "Give the risk of death.", lambda i, a: {"environment/stay.csv": f"stay,ward\n{i},general{', palliative' if i < 2 else ''}"},
                answers=("1", "1", "0", "0", "0", "0", "0", "0"))
    assert answers.leaks(two) == ([], [])  # 1 in 28 is what chance does every day: no note, or nobody reads the notes
    flag = tasks(tmp_path / "e", 60, lambda i, a: "Give the risk of death.", lambda i, a: {"environment/stay.csv": f"stay,{i}\nflag,{a}\nsodium,1\nchloride,0"}, answers=("1", "0", "0"))
    assert answers.leaks(flag) == ([said], [])  # a whole line tells too: the numbers 0 and 1 alone are in every task


def test_nothing_after_the_prediction_time_is_shown(tmp_path):
    until = datetime(2150, 3, 4, 12, 30)
    t = task(tmp_path / "good", **{"environment/labs.csv": "time,v\n2150-03-04 12:29:00,1\n2150-03-04T12:30,2\n", "environment/note.txt": "born 2100-01-01, code 2180-13-45, today 2150-03-04"})
    assert problems(t, licensed=True, until=until) == []
    for name, late in (("environment/labs.csv", "2150-03-04 12:31:00"), ("environment/secs.csv", "2150-03-04 12:30:01"), ("environment/people.csv", "dod\n2150-03-05\n"), ("instruction.md", "He died on 2150-08-13.")):
        t = task(tmp_path / ("bad-" + name.replace("/", "-")), **{name: late})
        assert problems(t, licensed=True, until=until) == [f"{name} shows a date after the moment of the prediction"]
        assert problems(t, licensed=True) == []  # a task that states no time is not checked


def test_the_moment_of_the_prediction_may_have_a_time_zone(tmp_path):
    from datetime import timezone

    t = task(tmp_path, **{"environment/labs.csv": "2150-03-04 12:31:00"})
    assert len(problems(t, licensed=True, until=datetime(2150, 3, 4, 12, 30, tzinfo=timezone.utc))) == 1


def test_a_named_answer_file_must_be_there(tmp_path):
    assert problems(task(tmp_path), licensed=True, answers=["tests/none.txt"]) == ["tests/none.txt is named as an answer file, and isn't there"]


def test_a_task_names_no_folder_of_this_machine(tmp_path):
    t = task(tmp_path, **{"environment/Dockerfile": "# made from /srv/hospital/mimic\n", "environment/scan.png": "\0/srv/hospital"})
    assert problems(t, licensed=True, private=["/srv/hospital", ""]) == ["environment/Dockerfile names something of this machine or of today"]


# ---- the same tasks ----


# ---- a fair score ----


@pytest.mark.parametrize("change, problems", [
    ({}, 0), ({"wrong": 1.0}, 1), ({"half": 1.0}, 1), ({"none": 1.0}, 2), ({"right": None}, 1), ({"none": None}, 0), ({"wrong": None}, 1), ({"half": None}, 1),
    ({"broken": 0.5}, 0), ({"broken": 1.0}, 1), ({"broken": None}, 1), ({"none": 0.6}, 1), ({"right": 0.0, "wrong": 1.0, "half": 0.5, "none": 0.5}, 4)])
def test_the_right_answers_score_best_and_giving_up_never_pays(change, problems):
    values = {"right": 1.0, "wrong": 0.0, "broken": 0.0, "half": 0.5, "none": 0.0, **change}
    scores = {a: Score(value=v, no_value="" if v is not None else "no value") for a, v in values.items()}
    assert len(fair_score.problems(scores)) == problems


def test_every_agent_needs_a_score():
    assert fair_score.problems({"right": Score(value=1.0)}) == [f"no score for the agent '{a}'" for a in ("wrong", "broken", "half", "none")]


def test_a_lower_is_better_score():
    scores = {a: Score(value=v) for a, v in {"right": 0.0, "wrong": 9.0, "broken": 9.0, "half": 4.0, "none": 9.0}.items()}
    assert fair_score.problems(scores, "lower") == [] and len(fair_score.problems(scores, "higher")) == 5


def test_a_score_of_parts_only_must_differ_between_the_agents():
    parts = lambda auroc, brier: Score(value=None, no_value="the authors give two numbers", parts={"auroc": auroc, "brier": brier})  # noqa: E731
    fair = {"right": parts(100, 0.0), "wrong": parts(0, 1.0), "broken": parts(0, 1.0), "half": parts(100, 0.2), "none": parts(50, 0.25)}
    assert fair_score.problems(fair) == []
    assert fair_score.problems({**fair, "none": parts(100, 0.0)}) == ["an agent that answers nothing scores as well as one that is right"]


# ---- the Core stays small and protected ----


def test_a_task_has_five_places_and_nothing_else(tmp_path):
    t = task(tmp_path)
    (t / "answer_key.sh").write_text("echo 4.4\n")
    assert problems(t, licensed=False) == [f"answer_key.sh is in the task, and outside {', '.join(task_safety.PLACES)}"]


def test_what_all_tasks_share_is_seen_by_the_agent(tmp_path):
    t, shared = task(tmp_path), tmp_path / "shared"
    shared.mkdir()
    (shared / "table.csv").write_text("a,b\n")
    assert shared / "table.csv" in task_safety.visible(t, shared) and shared / "table.csv" not in task_safety.visible(t)


@pytest.mark.parametrize("pack", ["gz", "bz2", "xz", "zip", "tar", "tar.gz"])
def test_a_packed_file_is_read_to_its_end(tmp_path, pack):
    import bz2, gzip, io, lzma, tarfile, zipfile

    late = (b"x" * 80 + b"\n") * 20 + b"measured 2150-03-09 10:00\n"
    box = io.BytesIO()
    if pack == "zip":
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("a/labs.csv", late)
    elif pack.startswith("tar"):
        with tarfile.open(fileobj=box, mode="w:gz" if pack == "tar.gz" else "w") as z:
            info = tarfile.TarInfo("labs.csv")
            info.size = len(late)
            z.addfile(info, io.BytesIO(late))
    else:
        box.write({"gz": gzip.compress, "bz2": bz2.compress, "xz": lzma.compress}[pack](late))
    t = task(tmp_path)
    (t / "environment/data.bin").write_bytes(box.getvalue())
    assert problems(t, licensed=False, until=datetime(2150, 3, 4)) == ["environment/data.bin shows a date after the moment of the prediction"]
    assert task_safety.unread(t) == []


def test_a_file_too_large_to_unpack_counts_as_not_read(tmp_path, monkeypatch):
    import gzip

    monkeypatch.setattr(task_safety, "MOST", 100)
    t = task(tmp_path)
    (t / "environment/big.gz").write_bytes(gzip.compress(b"a line\n" * 50))
    (t / "environment/broken.gz").write_bytes(gzip.compress(b"a line\n" * 5)[:-9])
    assert task_safety.unread(t) == ["environment/big.gz", "environment/broken.gz"]


@pytest.mark.parametrize("shown,late", [("21500305T1000", True), ("2150/03/05 10:00", True), ("2150-03-04,13:00", True), ("2150-03-04\t13:00:30", True),
                                        ("2150-03-04,11:00", False), ("2150-03-04", False), ("21500305", False), ("id 215003051000", False)])
def test_a_date_is_read_in_the_forms_a_table_has(tmp_path, shown, late):
    t = task(tmp_path, **{"environment/data.csv": f"k,{shown},4.1"})
    assert bool(problems(t, licensed=False, until=datetime(2150, 3, 4, 12, 0))) is late


def test_a_task_without_a_readable_date_is_said_so(tmp_path):
    assert task_safety.undated(task(tmp_path / "a", **{"environment/data.csv": "hour 150,k,4.1"}))
    assert not task_safety.undated(task(tmp_path / "b", **{"environment/data.csv": "2150-03-04,k,4.1"}))


def test_a_scorer_is_trusted_only_if_it_does_not_read_the_machine(tmp_path, monkeypatch):
    import random, sys, textwrap

    from medomni.core.protocol import Result
    from medomni.pipeline.review import fair

    (tmp_path / "score.py").write_text(textwrap.dedent("""
        import os, random
        from medomni.core.protocol import Score, Scorer
        class Plain(Scorer):
            def score(self, results): return Score(value=float(sum(r.finished for r in results)))
        class Reads(Scorer):
            def score(self, results): return Score(value=5.0 if os.getenv("MODEL") else 1.0)
        class Unsteady(Scorer):
            def score(self, results): return Score(value=random.random())
        """))
    monkeypatch.syspath_prepend(str(tmp_path))
    import score

    results = [Result(task=BuiltTask(name="t", about={}), finished=True, folder=tmp_path)]
    make = lambda cls: cls(tmp_path, "main", tmp_path, tmp_path)  # noqa: E731
    assert fair._score(make(score.Plain), results) == Score(value=1.0)
    assert fair._score(make(score.Reads), results) == "the scorer reads the environment of the machine: MODEL"
    assert fair._score(make(score.Unsteady), results) == "the same results give another score the second time"
    del sys.modules["score"]


def test_a_long_number_in_a_recipe_is_read_quickly(tmp_path):
    import time

    write(tmp_path, {"digits.txt": "7" * 400_000})
    start = time.time()

    clean.problems(tmp_path)
    assert time.time() - start < 2


def test_a_shared_line_is_read_at_the_moment_of_the_task_it_names(tmp_path):
    write(tmp_path, {"shared/labs.csv": "stay-1,2150-03-01 10:00,4.1\nstay-2,2150-03-05 10:00,3.9\n", "shared/note.txt": "made in /srv/hospital"})
    until = {"stay-1": datetime(2150, 3, 2), "stay-2": datetime(2150, 3, 6)}
    assert task_safety.shared(tmp_path / "shared", until, ["/srv/hospital"]) == {
        "Nothing from the future": [], "Names this machine": ["shared/note.txt names something of this machine or of today"]}
    late = task_safety.shared(tmp_path / "shared", {**until, "stay-2": datetime(2150, 3, 4)}, [])
    assert late["Nothing from the future"] == ["shared/labs.csv shows a date after the moment of the prediction"]
    assert task_safety.shared(tmp_path / "shared", {"stay-1": None}, []) == {"Nothing from the future": [], "Names this machine": []}


# ---- rules that a test must notice when they are taken out --------------------------------


def test_a_packed_file_is_read_past_its_first_block_and_not_too_deep(tmp_path):
    import gzip, io, zipfile

    t = task(tmp_path / "long")
    (t / "environment/long.gz").write_bytes(gzip.compress(b"a line of the record\n" * 20000 + b"measured 2150-03-09 10:00\n"))
    assert problems(t, licensed=False, until=datetime(2150, 3, 4)) == ["environment/long.gz shows a date after the moment of the prediction"]
    content = b"measured 2150-03-09 10:00\n"
    for _ in range(5):  # a zip in a zip in a zip ...: beyond three, nobody has looked, and `unread` says so
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("inner", content)
        content = box.getvalue()
    t = task(tmp_path / "deep")
    (t / "environment/deep.zip").write_bytes(content)
    assert task_safety.unread(t) == ["environment/deep.zip"]


def test_a_utf_16_file_is_read(tmp_path):
    t = task(tmp_path)
    (t / "environment/note.txt").write_bytes("measured 2150-03-09 10:00".encode("utf-16"))
    assert problems(t, licensed=False, until=datetime(2150, 3, 4)) == ["environment/note.txt shows a date after the moment of the prediction"]


def test_a_copy_in_the_shared_folder_is_a_leak_and_an_empty_file_is_none(tmp_path):
    found = tasks(tmp_path, 4, lambda i, a: "Give the risk of death.", lambda i, a: {"tests/key.json": json.dumps({"id": i, "risk": [i / 7, 1 - i / 7]})})
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/k.json").write_bytes((found["t02"] / "tests/key.json").read_bytes())
    assert answers.leaks(found, tmp_path / "shared")[0] == ["t02: the agent can read tests/key.json"]
    (found["t03"] / "tests/mask.png").write_bytes(b"\x89PNG\0\0 the mask of task 3")  # no text, so only the same bytes can tell
    (tmp_path / "shared/k.json").write_bytes((found["t03"] / "tests/mask.png").read_bytes())
    assert answers.leaks(found, tmp_path / "shared")[0] == ["t03: the agent can read tests/mask.png"]
    (tmp_path / "shared/k.json").write_text("")
    for folder in found.values():
        (folder / "tests/notes.txt").write_text("" if folder.name != "t01" else "one line")  # not alike in all, and empty in three
        (folder / "environment/empty.txt").write_text("")
    assert answers.leaks(found, tmp_path / "shared")[0] == []


def test_a_short_line_among_others_is_no_copy(tmp_path):
    values = ("4.25", "3.9", "5.1", "4.4")
    found = tasks(tmp_path, 8, lambda i, a: "What was the last value?", answers=values,
                  files=lambda i, a: {"environment/labs.csv": "".join(f"{values[(i + d) % 4]}\n" for d in range(4))})
    assert leaks(found) == []  # the line `4.4` alone is in many honest tables


def test_a_fixed_place_needs_three_tasks(tmp_path):
    assert leaks(tasks(tmp_path, 2, lambda i, a: f"Recorded outcome: {a}")) == []


def test_a_number_is_the_same_however_it_is_written(tmp_path):
    found = tasks(tmp_path, 6, lambda i, a: f"The last value was {float(a):.2f} mmol/L.", answers=("4.2", "3.9", "5.1"))
    assert leaks(found) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]


def test_an_answer_in_json_counts(tmp_path):
    found = tasks(tmp_path, 6, lambda i, a: f"Recorded outcome: {a}", lambda i, a: {"tests/answer.txt": "", "solution/solve.sh": "cat key", "tests/key.json": json.dumps({"outcome": a}, indent=2)})
    assert leaks(found) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]


def test_a_tell_tale_in_a_shared_line_that_names_its_task(tmp_path):
    found = tasks(tmp_path, 60, lambda i, a: "Give the risk of death.", answers=("1", "0", "0"))
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/wards.csv").write_text("".join(f"t{i:02d},{'palliative' if i % 3 == 0 else 'general'}\n" for i in range(60)))
    assert answers.leaks(found, tmp_path / "shared")[0] == ["shared/wards.csv: something stands in exactly the tasks that share one answer"]


def test_a_sign_that_only_looks_like_a_digit_stops_nothing(tmp_path):
    found = tasks(tmp_path, 6, lambda i, a: f"The count was 3.2 × 10⁶ per litre, ½ of normal, on ward ٣. Recorded outcome: {a}")
    assert leaks(found) == ["instruction.md: the answer stands at a fixed place, in 6 tasks"]  # MedAgentsBench has such a question
