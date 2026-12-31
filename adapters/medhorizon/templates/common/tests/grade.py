"""Grades with the authors' own answer parser, taken from their repository."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/tests")
from benchmark import extract_answer  # noqa: E402

gold = json.loads(Path("/tests/gold.json").read_text())
answer = Path("/answer/answer.txt")
raw = answer.read_text(errors="replace") if answer.is_file() else ""
d = {"status": "graded", "raw": raw[:2000], "strict": extract_answer(raw), "legacy": extract_answer(raw, "legacy")}
if not raw.strip():
    d["status"] = "no_answer"
elif d["strict"] is None:
    d["status"] = "bad_format"
out = Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
(out / "detail.json").write_text(json.dumps(d))
(out / "reward.json").write_text(json.dumps({"reward": int(d["strict"] == gold["answer"]),
                                             "legacy": int(d["legacy"] == gold["answer"])}))
