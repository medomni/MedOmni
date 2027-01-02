"""FHIR-AgentBench's scorer: a task that ends with no reward counts the same way in the answer correctness and in its parts."""
import json
import shutil
import subprocess
import sys


def scored(repo, tmp_path, rows, no_evidence):
    """What `score.py` writes for a run whose `results.jsonl` is `rows`; `cases.py` puts the script beside `no_evidence.json`."""
    script, run = tmp_path / "score", tmp_path / "run"
    script.mkdir()
    run.mkdir()
    shutil.copy(repo / "adapters/fhir-agentbench/score.py", script)
    (script / "no_evidence.json").write_text(json.dumps(no_evidence))
    (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    out = run / "score.json"
    p = subprocess.run([sys.executable, "-B", str(script / "score.py"), "--run", str(run), "--out", str(out)],
                       check=False, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(out.read_text())


def row(task, rewards, status="graded", why=None):
    return {"task": task, "status": status, "why": why, "rewards": rewards}


def test_nothing_to_find_and_nothing_found_is_right(repo, tmp_path):
    got = scored(repo, tmp_path, [row("question-42", None, "failed", "no reward")], ["question-42"])
    assert got == {"value": 1.0, "parts": {"precision": 1.0, "recall": 1.0}}


def test_something_to_find_and_nothing_found_is_wrong(repo, tmp_path):
    got = scored(repo, tmp_path, [row("question-7", None, "out_of_time")], ["question-42"])
    assert got == {"value": 0.0, "parts": {"recall": 0.0}}


def test_graded_rows_keep_their_rewards(repo, tmp_path):
    rows = [row("question-1", {"reward": 1, "precision": 0.5, "recall": 1}), row("question-2", {"reward": 0, "precision": 1, "recall": 0})]
    assert scored(repo, tmp_path, rows, ["question-42"]) == {"value": 0.5, "parts": {"precision": 0.75, "recall": 0.5}}


def test_a_run_with_every_kind_of_row(repo, tmp_path):
    rows = [row("question-1", {"reward": 1, "precision": 1, "recall": 1}), row("question-2", {"reward": 0, "precision": 0, "recall": 0}),
            row("question-42", None, "failed", "no reward"), row("question-7", None, "failed", "no reward")]
    assert scored(repo, tmp_path, rows, ["question-42"]) == {"value": 0.5, "parts": {"precision": 0.6667, "recall": 0.5}}
