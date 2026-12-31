"""One case, scored by the authors' code as if it were their whole task. The official score is not the mean of these:
score.py gives all cases of a task to the authors' code together."""
import json
from pathlib import Path

import replay

key, out = json.loads(Path("/tests/key.json").read_text()), Path("/logs/verifier")
exp = replay.experiment(key["dataset"], key["task"])
entry = replay.read(exp, key["GT"], Path("/workspace"))
measure, value = replay.alone(exp, entry)
(out / "detail.json").write_text(json.dumps({"measure": measure or "none: the authors' measure has no value for this answer"}))
(out / "reward.txt").write_text(str(value or 0.0))
