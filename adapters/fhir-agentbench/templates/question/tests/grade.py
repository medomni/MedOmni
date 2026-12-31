"""Hand the agent's answer to the authors' evaluation_metrics.py, unchanged, as one line of their results file."""
import json, os, pathlib, subprocess, sys

AUTHORS = pathlib.Path("/tests/authors")  # their script, and their answer file cut to this question
out, work = pathlib.Path("/logs/verifier"), pathlib.Path("/tmp/scoring")
for d in (out, work):
    d.mkdir(parents=True, exist_ok=True)
record = pathlib.Path("/record/calls.jsonl")
if not record.is_file():
    sys.exit("the record server left no record: our failure, no reward")
retrieved = {}
for line in record.read_text().splitlines():
    call = json.loads(line)
    if call["status"] == 500:
        sys.exit("the record server failed during the run: our failure, no reward")
    if call["ids"]:
        retrieved.setdefault(call["type"], {}).update(dict.fromkeys(call["ids"]))
answer = pathlib.Path("/workspace/answer.txt")
row = {**json.loads(pathlib.Path("/tests/question.json").read_text()), "trace": [], "usage": None}
if answer.is_file():
    row |= {"agent_answer": answer.read_text(errors="replace"), "agent_fhir_resources": {t: list(ids) for t, ids in retrieved.items()}, "error": None}
else:  # what the authors' runner writes for an agent that ended with no answer
    row |= {"agent_answer": None, "agent_fhir_resources": None, "error": "the agent wrote no answer"}
(work / "answer.json").write_text(json.dumps([row]))
try:
    p = subprocess.run([sys.executable, "evaluation_metrics.py", "--input", work / "answer.json", "--output_dir", work / "out", "--model", os.environ["JUDGE_MODEL"],
                        "--num_processes", "1"], cwd=AUTHORS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=540)
except subprocess.TimeoutExpired:  # the authors ask the judge again until it says 0 or 1
    sys.exit("the judge gave no verdict in time: our failure, no reward")
# The authors' script counts an answer as wrong when the judge can't be reached. That is our failure, not the agent's.
failed = [x for x in p.stdout.splitlines() if x.startswith("Error processing during")]
if failed or p.returncode:
    sys.exit("the authors' script or the judge failed: our failure, no reward\n" + "\n".join(failed or p.stdout.splitlines()[-5:]))
scored = json.loads((work / "out/answer_eval.json").read_text())[0]
reward = {"reward": scored["answer_correctness"], "precision": scored["precision"], "recall": scored["recall"]}
(out / "detail.json").write_text(json.dumps({"null_check": scored["agent_answer_normalized"], "retrieved": {t: len(ids) for t, ids in retrieved.items()}}))
# The authors leave a question out of the mean precision or recall when it has none, so it is left out here too.
(out / "reward.json").write_text(json.dumps({k: v for k, v in reward.items() if v is not None}))
