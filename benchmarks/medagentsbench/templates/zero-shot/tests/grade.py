"""Hand the agent's letter to the authors' scoring code."""
import json
import pathlib
import sys

sys.path.insert(0, "/tests")
from authors import calculate_accuracy

case = json.loads(pathlib.Path("/tests/case.json").read_text())
answer = pathlib.Path("/workspace/answer.txt")
# the authors strip the answer too; a missing one can't be a letter
case["predicted_answer"] = answer.read_text(encoding="utf-8", errors="replace").strip() if answer.is_file() else ""
out = pathlib.Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
(out / "reward.txt").write_text(str(int(calculate_accuracy([case]))))
