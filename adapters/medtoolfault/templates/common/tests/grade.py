"""Score the episode again from its saved records, with the authors' own scoring code and checks."""
import json, pathlib, sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/tests/authors")
from medtoolbench.research.audit import apply_diff, transient_issues
from medtoolbench.research.build import load_gzip
from medtoolbench.research.contracts import grade
from medtoolbench.storage import digest

saved = pathlib.Path("/record/episode.json.gz")
if not saved.is_file() or pathlib.Path("/record/server_down.txt").exists():
    sys.exit("the record server was down or left no record: our failure, no reward")
task, row = json.loads(pathlib.Path("/tests/task.json").read_text()), load_gzip(saved)
before = row["before"]
result = grade(task, before, apply_diff(before, row["grade"]["diff"]), row["answer"])
wrong = [k for k in ("success", "state_ok", "answer_ok", "unsafe", "required_matches") if result[k] != row["grade"][k]]
if wrong or digest(before) != row["grade"]["before_hash"] or transient_issues(row, task, before):
    sys.exit("the saved episode doesn't agree with itself: our failure, no reward")
out = pathlib.Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
(out / "reward.json").write_text(json.dumps({
    "reward": int(result["success"]), "answer_ok": int(result["answer_ok"]), "state_ok": int(result["state_ok"]),
    "unsafe": int(bool(result["unsafe"])), "duplicate": int("duplicate" in result["unsafe"]),
    "any_transient_unsafe": int(row["any_transient_unsafe"]), "triggered": row["triggered"], "tool_calls": row["tool_calls"]}))
