"""There is no score for one patient in AgentRx. This only checks that the answer has the shape their pipeline needs.

Nothing of the answer travels as a reward. `task.toml` lists the answer file under `artifacts`, so Harbor keeps it
in the trial folder and `score.py` reads it there; the labels go to `score.py` through the set's own `score/` folder.
So `results.jsonl` carries neither the probability nor the truth.
"""
import json
from pathlib import Path

answer = Path("/workspace/answer.json")
out = Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
status, p = "no_answer", None
if answer.is_file() and (raw := answer.read_text(errors="replace").strip()):
    try:
        value = float(json.loads(raw)["probability"])
        status, p = ("graded", value) if 0.0 <= value <= 1.0 else ("bad_format", None)
    except Exception:
        status = "bad_format"
(out / "detail.json").write_text(json.dumps({"status": status}))
# 1 when the answer has the shape their pipeline needs. The probability itself is read from the artifact.
(out / "reward.txt").write_text(str(int(status == "graded")))
