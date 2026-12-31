"""The authors' side, in the tests' image: their scripts build the database again and their scoring code asks and scores.

It reads nothing of cases.py but the number of patients. Our side is only the built tasks, at /built: each one's tests
score the same replies. It writes authors.json: their questions, their key, both sides' scores of each reply.
"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = ["/adapter", "/code"]
import pandas as pd
import qa_eval
from in_image import database

BUILT = Path("/built/tasks")
#: Replies that test each rule of the authors' scoring, for a true value v (nan: the record holds none).
REPLIES = {
    "right": lambda v: f"VERDICT: {v:.12f}" if v == v else "VERDICT: None",
    "off by 0.009": lambda v: f"VERDICT: {(v if v == v else 0) + 0.009:.12f}",
    "off by 0.02": lambda v: f"VERDICT: {(v if v == v else 0) + 0.02:.12f}",
    "off by 0.5%": lambda v: f"VERDICT: {(v if v == v else 1) * 1.005:.12f}",
    "no data": lambda v: "VERDICT: not available",
    "in words": lambda v: f"I looked at the chart.\nThe value is {v if v == v else 0:.6f}",
    "no reply": lambda v: None,
}


class NoSession:
    def get_query_stats(self):
        return {"query_count": 0, "query_time_total_sec": 0.0}

    def close(self):
        pass


def ask(rows, reply):
    """The authors' evaluation of these questions, with our reply in the model's place. Also what it would have said to the model."""
    said = []

    def replied(items, *_, **__):
        for item in items:
            said.append((item["patient_info"]["stay_id"], item["label"], [m["content"] for m in item["messages"]]))
            text = reply(item["label"])
            item["verdict"] = None if text is None else qa_eval._parse_qa_verdict(text, answer_type=item["answer_type"])

    qa_eval._create_code_session = lambda **_: NoSession()
    qa_eval._run_react_loops_api = replied
    return qa_eval.evaluate_qa_performance(func=None, func_code="", dataset_df=rows, concept_name="", db_path="", provider="anthropic", max_patients=len(rows)), said


def concept(work):
    """One concept, as a whole and question by question."""
    name, tasks = work
    rows = pd.read_csv(f"/tmp/home/data/MIMICIV_{name}_dataset/{name}.csv")
    rows = rows[rows["split"] == "test"]
    built = {}
    for t in tasks:
        r = pd.read_csv(BUILT / t / "tests/row.csv").iloc[0]
        built[(r["question"], int(r["stay_id"]))] = t
    named = [built.get((q, int(s))) for q, s in zip(rows["question"], rows["stay_id"])]
    rows = rows.assign(task=named).dropna(subset=["task"])
    out = {"questions": {}, "key": {}, "scores": [], "whole": {}}
    for i in range(len(rows)):
        one = rows.iloc[[i]]
        task = one["task"].iloc[0]
        for kind, reply in REPLIES.items():
            found, said = ask(one, reply)
            _, label, messages = said[0]
            out["scores"].append([task, kind, reply(label), found["correct"]])
        out["questions"][task], out["key"][task] = "\n\n".join(messages), None if math.isnan(label) else label
    for kind, reply in REPLIES.items():
        out["whole"][kind] = ask(rows, reply)[0]["qa_accuracy"]
    return out


def load_tests(tests):
    """In a new process: the tests of one built task, with the task's own copy of the authors' code."""
    for name in ("qa_eval", "duckdb_session", "llm_client", "vllm_server"):
        sys.modules.pop(name, None)
    sys.path.insert(0, str(tests))
    import grade
    assert Path(grade.qa_eval.__file__).is_relative_to(tests)


def ours(work):
    """These tasks' tests on the same replies. The code is the same in every task, which is checked first; the row is its own."""
    grade = sys.modules["grade"]
    return [grade.right(BUILT / t / "tests/row.csv", text) for t, _, text, _ in work]


def same_tests(tasks):
    def code(t):
        return {str(p.relative_to(BUILT / t)): p.read_bytes() for p in sorted((BUILT / t / "tests").rglob("*")) if p.is_file() and p.name != "row.csv"}
    first = code(tasks[0])
    return all(code(t) == first for t in tasks)


if __name__ == "__main__":
    database(to=Path("/cache"))
    tasks = sorted(p.name for p in BUILT.iterdir())
    if not same_tests(tasks):
        sys.exit("the tasks' tests are not all the same code")
    by = {}
    for t in tasks:  # sofa-q1-01 -> sofa
        by.setdefault(t.rsplit("-", 2)[0].replace("-", "_"), []).append(t)
    done = {"questions": {}, "key": {}, "scores": [], "whole": {k: [] for k in REPLIES}}
    with ProcessPoolExecutor(8) as pool:
        for found in pool.map(concept, by.items()):
            done["questions"].update(found["questions"])
            done["key"].update(found["key"])
            done["scores"] += found["scores"]
            for k, v in found["whole"].items():
                done["whole"][k].append(v)
    with ProcessPoolExecutor(8, initializer=load_tests, initargs=(BUILT / tasks[0] / "tests",)) as pool:
        size = 500
        rewards = [r for part in pool.map(ours, [done["scores"][i:i + size] for i in range(0, len(done["scores"]), size)]) for r in part]
    done["scores"] = [[t, k, theirs, mine] for (t, k, _, theirs), mine in zip(done["scores"], rewards)]
    Path("/out/authors.json").write_text(json.dumps(done))
