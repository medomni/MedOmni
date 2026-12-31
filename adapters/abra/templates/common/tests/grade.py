"""The authors' scoring of one recorded episode."""
import json
import sys
from pathlib import Path

from src.scoring import outcome
from src.tasks.base_task import Task

RECORD = Path("/record")
SCORERS = {  # BenchmarkRunner._get_scorer
    "state_diff_scorer": outcome.StateDiffScorer, "exact_match_scorer": outcome.ExactMatchScorer, "iou_scorer": outcome.IoUScorer,
    "point_distance_scorer": outcome.PointDistanceScorer, "longitudinal_scorer": outcome.LongitudinalScorer, "birads_report_scorer": outcome.BiRADSReportScorer,
}
task = Task(json.loads(Path("/tests/task.json").read_text()))
if (RECORD / "broken").exists():
    sys.exit("the viewer broke: " + (RECORD / "broken").read_text())  # no score: our failure, not the agent's
calls, state = (json.loads((RECORD / f).read_text()) for f in ("trajectory.json", "final_state.json"))
try:
    got = SCORERS[task.scorer]().score(task, calls, state).to_dict()
except Exception as e:  # arguments their scoring can't read, such as a word for a number: an error in their runner, counted as 0
    print(f"the authors' scoring failed: {type(e).__name__}: {e}")
    got = {"aggregate": 0.0, "planning": 0.0, "execution": 0.0, "outcome": 0.0}
print(json.dumps(got))
Path("/logs/verifier/reward.json").write_text(json.dumps({"reward": got["aggregate"], **{k: got[k] for k in ("planning", "execution", "outcome")}}))
