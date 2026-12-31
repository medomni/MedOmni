"""Grade one BioXArena task with the authors' own grade.py, in the verifier container.

Reads the collected submission from /logs/artifacts, the held-out answers from /tests/answers.csv,
and writes /logs/verifier/reward.txt (the authors' normalized 0-1 score) and /logs/verifier/detail.json.
A crash of the grader itself writes no reward, so the kit can call it our failure.
"""
import importlib.util
import json
import sys
from pathlib import Path

LOGS = Path("/logs/verifier")
TESTS = Path("/tests")
# In a separate verifier Harbor re-creates each artifact at its original source path.
CANDIDATES = [Path("/workspace/submission.csv"), Path("/logs/artifacts/workspace/submission.csv"),
              Path("/logs/artifacts/submission.csv")]
SUB = next((p for p in CANDIDATES if p.is_file()), CANDIDATES[0])


def finish(status, reward=None, **extra):
    LOGS.mkdir(parents=True, exist_ok=True)
    LOGS.joinpath("detail.json").write_text(json.dumps({"status": status, **extra}, default=str))
    if reward is not None:
        LOGS.joinpath("reward.txt").write_text(f"{float(reward):.6f}")
    sys.exit(0)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


meta = json.loads((TESTS / "meta.json").read_text())
sys.path.insert(0, str(TESTS / "upstream"))
import pandas as pd  # noqa: E402

from tasks.utils import InvalidSubmissionError  # noqa: E402

authors_eval = load("bx_eval", TESTS / "upstream/evaluation/evaluate_llm_agents.py")
grade_mod = load("bx_grade", TESTS / "upstream/tasks" / meta["domain"] / meta["task"] / "grade.py")
info = authors_eval.infer_metric_info(grade_mod)

if not SUB.is_file():
    finish("no_answer", 0.0, metric=info.name, remark="no submission.csv was collected")
try:
    submission = pd.read_csv(SUB)
    answers = pd.read_csv(TESTS / "answers.csv")
except Exception as exc:
    finish("bad_format", 0.0, metric=info.name, remark=f"unreadable csv: {exc}")

try:
    raw = float(grade_mod.grade(submission, answers))
    if raw != raw or raw in (float("inf"), float("-inf")):
        finish("bad_format", 0.0, metric=info.name, raw=None,
               remark="the authors' grader returned a non-finite score (degenerate prediction)")
    normalized = authors_eval.normalize_score(raw, info)
except (InvalidSubmissionError, ValueError, KeyError, TypeError, IndexError) as exc:
    finish("bad_format", 0.0, metric=info.name, remark=f"{type(exc).__name__}: {exc}")
except Exception as exc:  # the grader itself broke: no reward, our failure
    finish("grader_error", None, metric=info.name, remark=f"{type(exc).__name__}: {exc}")

finish("graded", normalized, metric=info.name, normalization=info.normalization,
       raw=raw, rows=int(len(submission)))
